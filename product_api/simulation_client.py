"""Bounded HTTP adapter to the sole scientific server; never loads model weights."""
from __future__ import annotations

import copy
import json
import math
import threading
import time
from urllib.parse import urlsplit

import httpx
import numpy as np

from contracts.engine import decode_array, validate_phase, validate_rollout, validate_steps
from serve import validate_metadata


class SimulationServiceError(RuntimeError):
    """Safe upstream failure; exception text contains no input or private URL."""


class SimulationClient:
    def __init__(self, base_url: str = 'http://127.0.0.1:8000', *, transport=None, connect_timeout: float = 5.0):
        url = urlsplit(base_url)
        # Administrative configuration only; restrict to numeric loopback to avoid
        # DNS rebinding, remote credentials and user-controlled SSRF destinations.
        if url.scheme != 'http' or url.hostname not in ('127.0.0.1', '::1') or url.username or url.password or url.path not in ('', '/') or url.query or url.fragment:
            raise ValueError('Simulation URL must be a fixed HTTP loopback origin')
        try:
            port = url.port
        except ValueError:
            raise ValueError('Invalid simulation port') from None
        if port is None or not 1 <= port <= 65535:
            raise ValueError('Explicit valid simulation port required')
        self._client = httpx.Client(base_url=base_url.rstrip('/'), timeout=httpx.Timeout(5, connect=1, pool=1),
                                    limits=httpx.Limits(max_connections=1, max_keepalive_connections=1),
                                    follow_redirects=False, trust_env=False, transport=transport)
        self._lock = threading.Lock()
        start_time = time.monotonic()
        last_exc: Exception | None = None
        while True:
            try:
                self._meta = self._read_metadata()
                self._identity = self._key(self._meta)
                break
            except Exception as exc:
                last_exc = exc
                if (time.monotonic() - start_time) >= connect_timeout:
                    self._client.close()
                    raise last_exc
                time.sleep(0.05)

    @staticmethod
    def _key(meta):
        return tuple(meta[k] for k in ('model_hash', 'transform_version', 'grid_hash', 'schema_version'))

    def _request(self, method, path, payload=None, maximum=2 * 1024 * 1024):
        deadline = time.perf_counter() + 5
        try:
            with self._client.stream(method, path, json=payload) as response:
                if response.status_code != 200:
                    raise SimulationServiceError(f'Simulation service returned status {response.status_code}')
                data = bytearray()
                for chunk in response.iter_bytes():
                    if time.perf_counter() > deadline:
                        raise SimulationServiceError('Simulation response deadline exceeded')
                    if len(data) + len(chunk) > maximum:
                        raise SimulationServiceError('Simulation response too large')
                    data.extend(chunk)
                parsed = json.loads(data)
                if not isinstance(parsed, dict):
                    raise ValueError('Expected object')
                return parsed
        except SimulationServiceError:
            raise
        except (httpx.HTTPError, ValueError, TypeError, RecursionError):
            raise SimulationServiceError('Simulation service unavailable or returned malformed data') from None

    def _read_metadata(self):
        health = self._request('POST', '/health', maximum=4096)
        if health.get('status') != 'ready':
            raise SimulationServiceError('Simulation service is not ready')
        meta = self._request('GET', '/metadata', maximum=64 * 1024)
        class MetadataOnly:
            def metadata(self):
                return meta
        try:
            validate_metadata(MetadataOnly())
            if meta.get('is_dev_mock'):
                raise ValueError('Mock upstream forbidden')
            if health.get('model_name') != meta['model_name']:
                raise ValueError('Model name changed')
        except (ValueError, KeyError, TypeError):
            raise SimulationServiceError('Simulation metadata is incompatible') from None
        return meta

    def check_ready(self):
        if not self._lock.acquire(blocking=False):
            return False
        try:
            if self._key(self._read_metadata()) != self._identity:
                raise SimulationServiceError("Model changed; restart product service")
            return True
        finally:
            self._lock.release()

    def metadata(self):
        return copy.deepcopy(self._meta)

    def rollout(self, history_physical, phase, steps, delta_physical=None):
        history = decode_array(np.asarray(history_physical).tolist(), (3, 6, 32, 36))
        phase = validate_phase(phase)
        steps = validate_steps(steps)
        delta = None if delta_physical is None else decode_array(np.asarray(delta_physical).tolist(), (6, 32, 36))
        if not self._lock.acquire(blocking=False):
            raise SimulationServiceError('Product simulation capacity is busy')
        try:
            if self._key(self._read_metadata()) != self._identity:
                raise SimulationServiceError('Model changed; restart product service and reload contexts')
            body = self._request('POST', '/simulate', {'init_states': history.tolist(), 'doy_sincos': phase,
                                'steps': steps, 'perturbation': None if delta is None else delta.tolist()}, maximum=8 * 1024 * 1024)
            ms = body.get('inference_ms')
            if isinstance(ms, bool) or not isinstance(ms, (float, int)) or not math.isfinite(ms) or ms < 0:
                raise SimulationServiceError('Invalid upstream timing')
            try:
                out = decode_array(body['rollout'], (steps, 6, 32, 36))
                validate_rollout(out, steps)
            except (ValueError, TypeError, KeyError):
                raise SimulationServiceError('Invalid upstream forecast') from None
            if self._key(self._read_metadata()) != self._identity:
                raise SimulationServiceError('Model changed during simulation; result discarded')
            return out
        finally:
            self._lock.release()

    def close(self):
        self._client.close()
