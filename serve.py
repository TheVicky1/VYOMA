#!/usr/bin/env python3
"""Offline benchmark server: bounded admission, genuine CPU engine, physical JSON."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path
import threading
import time

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from contracts.engine import (
    CHANNELS, GRID_HASH, LATITUDES, LONGITUDES, UNITS, ClimateEngine,
    decode_array, validate_phase, validate_rollout, validate_steps,
)

ROOT = Path(__file__).resolve().parent
MAX_REQUEST_BYTES = 8 * 1024 * 1024
MAX_RESPONSE_BYTES = 80 * 1024 * 1024
logger = logging.getLogger('monsoon.serve')


def validate_metadata(engine: ClimateEngine) -> dict:
    """Check runtime invariants without requiring a schema library in serving."""
    meta = engine.metadata()
    expected = dict(channels=CHANNELS, units=UNITS, latitudes=LATITUDES,
                    longitudes=LONGITUDES, grid_hash=GRID_HASH, context_steps=3, max_steps=14)
    if not isinstance(meta, dict):
        raise ValueError('Engine metadata must be an object')
    for key, value in expected.items():
        if meta.get(key) != value:
            raise ValueError(f'Incompatible engine metadata: {key}')
    for key in ('schema_version', 'model_name', 'model_hash', 'transform_version'):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            raise ValueError(f'Missing engine identity: {key}')
    if not meta.get('is_dev_mock', False):
        digest = meta['model_hash']
        if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('model_hash must be a checkpoint SHA256')
        if meta.get('checkpoint_sha256') != digest:
            raise ValueError('model_hash must match the verified checkpoint identity')
    return meta


def create_app(engine: ClimateEngine | None = None, error_detail: str | None = None) -> FastAPI:
    """Injected engines are a test seam; production uses load_inference_engine."""
    app = FastAPI(title='Monsoon Twin Benchmark API', docs_url=None, redoc_url=None, openapi_url=None)
    app.router.redirect_slashes = False
    meta = validate_metadata(engine) if engine is not None else None
    app.state.engine = engine
    app.state.ready = engine is not None
    app.state.model_name = meta['model_name'] if meta else ''
    # Acquired before reading input. At most one simulation body/compute is admitted.
    # Worker releases the gate even when its HTTP client disconnects/cancels.
    gate = threading.Lock()

    @app.exception_handler(HTTPException)
    async def http_error(_request, exc):
        return JSONResponse({'error': 'RequestError', 'detail': exc.detail}, status_code=exc.status_code)

    @app.get('/metadata')
    async def metadata():
        if not app.state.ready:
            raise HTTPException(503, 'Inference engine is not ready')
        return meta

    @app.get('/health')
    @app.post('/health')
    async def health():
        if app.state.ready:
            return {'status': 'ready', 'model_name': app.state.model_name}
        return JSONResponse({'status': 'not_ready'}, status_code=503)

    def execute(history, phase, steps, delta, started):
        try:
            out = engine.rollout(history_physical=history, phase=phase, steps=steps, delta_physical=delta)
            validate_rollout(out, steps)
            # Validate float32 wire representation too: reject overflow during conversion.
            wire = np.asarray(out, dtype=np.float32)
            validate_rollout(wire, steps)
            data = {'rollout': wire.tolist(), 'inference_ms': (time.perf_counter() - started) * 1000}
            response = JSONResponse(data)
            if len(response.body) > MAX_RESPONSE_BYTES:
                raise RuntimeError('Response exceeds contract byte limit')
            return response
        except Exception:
            logger.exception('Engine execution or output validation failed')
            return JSONResponse({'error': 'InferenceFailure', 'detail': 'Simulation failed validation or execution'}, status_code=500)
        finally:
            gate.release()

    @app.post('/simulate')
    async def simulate(request: Request):
        if engine is None or not app.state.ready:
            raise HTTPException(503, 'Inference engine is not ready')
        if not gate.acquire(blocking=False):
            raise HTTPException(503, 'Simulation capacity is busy; retry later')
        worker_owns_gate = False
        started = time.perf_counter()
        try:
            content_length = request.headers.get('content-length')
            if content_length is not None:
                try:
                    length = int(content_length)
                except ValueError:
                    raise HTTPException(422, 'Invalid Content-Length') from None
                if length < 0 or length > MAX_REQUEST_BYTES:
                    raise HTTPException(413, 'Request body too large')
            raw = bytearray()
            async def read_body():
                async for chunk in request.stream():
                    if len(raw) + len(chunk) > MAX_REQUEST_BYTES:
                        raise HTTPException(413, 'Request body too large')
                    raw.extend(chunk)
            try:
                await asyncio.wait_for(read_body(), timeout=5)
            except asyncio.TimeoutError:
                raise HTTPException(408, 'Request body timeout') from None
            def unique_object(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError('Duplicate JSON field')
                    result[key] = value
                return result
            try:
                body = json.loads(raw, object_pairs_hook=unique_object)
                if not isinstance(body, dict):
                    raise ValueError('Request must be an object')
                if set(body) - {'init_states', 'doy_sincos', 'steps', 'perturbation'}:
                    raise ValueError('Unknown request field')
                steps = validate_steps(body['steps'])
                phase = validate_phase(body['doy_sincos'])
                history = decode_array(body['init_states'], (3, 6, 32, 36))
                delta = None if body.get('perturbation') is None else decode_array(body['perturbation'], (6, 32, 36))
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                raise HTTPException(422, 'Invalid JSON, tensor, phase or horizon') from None
            # Shield keeps the bounded worker alive until completion; no extra worker
            # can enter while a disconnected request's computation is still running.
            task = asyncio.create_task(run_in_threadpool(execute, history, phase, steps, delta, started))
            worker_owns_gate = True
            return await asyncio.shield(task)
        finally:
            if not worker_owns_gate:
                gate.release()

    return app


def load_inference_engine(artifact_dir: str = 'artifacts', dev_mock: bool = False) -> ClimateEngine:
    if dev_mock:
        from tests.platform.fixtures.mock_engine import DevMockClimateEngine
        engine = DevMockClimateEngine(artifact_dir=artifact_dir)
        logger.warning('Explicit development mock selected; not scientific evidence')
    else:
        import torch
        from inference.engine import load_engine
        torch.set_num_threads(4)
        path = Path(artifact_dir)
        if not path.is_absolute():
            path = ROOT / path
        engine = load_engine(artifact_dir=path, device='cpu')
    validate_metadata(engine)
    # Synthetic warmup only; never labelled or exposed as observed weather.
    history = np.broadcast_to(np.array([295, 4, 2, 1, 100500, 35], dtype='f4')[None, :, None, None], (3, 6, 32, 36)).copy()
    validate_rollout(engine.rollout(history, [0., 1.], 10, None), 10)
    return engine


def main():
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description='Offline genuine CPU benchmark server')
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--artifacts', default='artifacts')
    parser.add_argument('--dev-mock', action='store_true', help='Explicit test-only mock; never use for submission')
    args = parser.parse_args()
    engine = load_inference_engine(args.artifacts, args.dev_mock)
    uvicorn.run(create_app(engine), host=args.host, port=args.port, log_level='info')


if __name__ == '__main__':
    main()
