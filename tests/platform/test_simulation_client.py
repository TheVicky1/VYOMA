import json

import httpx
import numpy as np
import pytest

from product_api.simulation_client import SimulationClient, SimulationServiceError
from tests.platform.fixtures.mock_engine import DevMockClimateEngine
from tests.platform.fixtures.smoke_data import get_valid_history


def transport_case(fault=None):
    meta = DevMockClimateEngine().metadata()
    meta.update(is_dev_mock=False, model_hash='a' * 64, checkpoint_sha256='a' * 64)
    calls = []
    def handle(request):
        calls.append(request.url.path)
        if request.url.path == '/health':
            return httpx.Response(200, json={'status':'ready', 'model_name':meta['model_name']})
        if request.url.path == '/metadata':
            return httpx.Response(200, json=meta)
        body = json.loads(request.content)
        if fault == 'redirect':
            return httpx.Response(307, headers={'location':'http://evil.example'})
        if fault == 'busy':
            return httpx.Response(503)
        if fault == 'malformed':
            return httpx.Response(200, text='bad')
        out = np.repeat(np.asarray(body['init_states'])[-1:], body['steps'], axis=0)
        if fault == 'invalid':
            out[:,0] = 350
        if fault == 'model-change':
            meta.update(model_hash='b'*64, checkpoint_sha256='b'*64)
        return httpx.Response(200, json={'rollout':out.tolist(), 'inference_ms':True if fault == 'timing' else 1.})
    return httpx.MockTransport(handle), calls


@pytest.mark.parametrize('url', ['https://127.0.0.1:8000','http://example.com:8000','http://127.0.0.1:8000/x','http://user:pass@127.0.0.1:8000','http://127.0.0.1:8000?x=1'])
def test_only_fixed_loopback_configuration(url):
    with pytest.raises(ValueError):
        SimulationClient(url)


@pytest.mark.parametrize('fault',['redirect','busy','malformed','invalid','model-change','timing'])
def test_failed_upstream_never_becomes_forecast(fault):
    transport, calls = transport_case(fault)
    client = SimulationClient(transport=transport)
    try:
        with pytest.raises(SimulationServiceError):
            client.rollout(get_valid_history(), [0,1], 1)
        assert calls.count('/simulate') == 1  # Never retry automatically.
    finally:
        client.close()


def test_adapter_returns_valid_output_and_defensive_metadata():
    transport, _ = transport_case()
    client = SimulationClient(transport=transport)
    try:
        meta = client.metadata()
        meta['channels'][0] = 'wrong'
        assert client.metadata()['channels'][0] == 't2m'
        hist = get_valid_history()
        saved = hist.copy()
        result = client.rollout(hist, [0,1], 1)
        np.testing.assert_array_equal(result[0], hist[-1])
        np.testing.assert_array_equal(hist, saved)
    finally:
        client.close()


def test_connect_retry_loop_recovers_when_server_becomes_ready():
    meta = DevMockClimateEngine().metadata()
    meta.update(is_dev_mock=False, model_hash='a' * 64, checkpoint_sha256='a' * 64)
    attempts = 0

    def handle(request):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, json={'status': 'not_ready'})
        if request.url.path == '/health':
            return httpx.Response(200, json={'status': 'ready', 'model_name': meta['model_name']})
        if request.url.path == '/metadata':
            return httpx.Response(200, json=meta)
        return httpx.Response(200, json={})

    transport = httpx.MockTransport(handle)
    # Should retry and succeed on attempt 3
    client = SimulationClient(transport=transport, connect_timeout=1.0)
    try:
        assert client.metadata()['model_name'] == meta['model_name']
        assert attempts >= 3
    finally:
        client.close()

    # If it never becomes ready, it must raise SimulationServiceError within timeout
    never_ready_transport = httpx.MockTransport(lambda req: httpx.Response(503, json={'status': 'not_ready'}))
    with pytest.raises(SimulationServiceError):
        SimulationClient(transport=never_ready_transport, connect_timeout=0.1)
