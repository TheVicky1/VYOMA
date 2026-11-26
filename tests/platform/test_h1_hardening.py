"""Adversarial H1 tests: no network or scientific-score claims."""
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient

from serve import MAX_REQUEST_BYTES, create_app, load_inference_engine
from tests.platform.fixtures.mock_engine import DevMockClimateEngine
from tests.platform.fixtures.smoke_data import get_valid_history


def payload():
    return {'init_states': get_valid_history().tolist(), 'doy_sincos': [0., 1.], 'steps': 1}


@pytest.mark.parametrize('kind', ['nan', 'inf', 'cold', 'hot', 'rain', 'water', 'shape', 'list', 'exception'])
def test_bad_output_is_rejected_and_not_repaired(kind):
    class Bad(DevMockClimateEngine):
        def rollout(self, **kwargs):
            if kind == 'exception':
                raise RuntimeError('/private/secret-path must not leak')
            out = np.repeat(kwargs['history_physical'][-1:], kwargs['steps'], axis=0).copy()
            if kind == 'shape':
                return out[:, :, :-1]
            if kind == 'list':
                return out.tolist()
            channel, value = {'nan': (2, np.nan), 'inf': (2, np.inf), 'cold': (0, 233),
                              'hot': (0, 334), 'rain': (1, -1), 'water': (5, -1)}[kind]
            out[:, channel] = value
            self.last = out.copy()
            self.output = out
            return out
    engine = Bad()
    client = TestClient(create_app(engine))
    response = client.post('/simulate', json=payload())
    assert response.status_code == 500
    assert 'secret-path' not in response.text
    if hasattr(engine, 'last'):
        np.testing.assert_array_equal(engine.output, engine.last)
    assert client.post('/health').status_code == 200


def test_metadata_cannot_fall_back_to_unknown():
    class Bad(DevMockClimateEngine):
        def metadata(self):
            return {'model_name': 'bad'}
    with pytest.raises(ValueError):
        create_app(Bad())


def test_body_limit_and_malformed_input_release_admission():
    client = TestClient(create_app(DevMockClimateEngine()))
    for raw in ('[]', '{', '{"steps":1,"steps":2}', '[' * 2000):
        assert client.post('/simulate', content=raw).status_code == 422
    assert client.post('/simulate', content='{}', headers={'content-length': str(MAX_REQUEST_BYTES + 1)}).status_code == 413
    assert client.post('/simulate', content=b' ' * (MAX_REQUEST_BYTES + 1)).status_code == 413
    assert client.post('/simulate', json=payload()).status_code == 200
    assert client.post('/simulate/', json=payload()).status_code == 404


def test_busy_worker_keeps_health_responsive():
    entered, release = threading.Event(), threading.Event()
    class Slow(DevMockClimateEngine):
        def rollout(self, **kwargs):
            entered.set()
            assert release.wait(5)
            return super().rollout(**kwargs)
    with TestClient(create_app(Slow())) as client, ThreadPoolExecutor(1) as pool:
        future = pool.submit(client.post, '/simulate', json=payload())
        assert entered.wait(3)
        try:
            assert client.post('/health').status_code == 200
            assert client.post('/simulate', json=payload()).status_code == 503
        finally:
            release.set()
        assert future.result().status_code == 200
        assert client.post('/simulate', json=payload()).status_code == 200


def test_real_engine_load_and_hardened_api():
    engine = load_inference_engine()
    assert not engine.metadata().get('is_dev_mock', False)
    client = TestClient(create_app(engine))
    response = client.post('/simulate', json=payload())
    assert response.status_code == 200
    assert np.isfinite(np.asarray(response.json()['rollout'])).all()


def test_chunked_body_limit_without_content_length():
    client = TestClient(create_app(DevMockClimateEngine()))
    def chunks():
        for _ in range(9):
            yield b" " * (1024 * 1024)
    assert client.post('/simulate', content=chunks()).status_code == 413
    assert client.post('/simulate', json=payload()).status_code == 200


def test_failed_worker_releases_admission():
    class Once(DevMockClimateEngine):
        calls = 0
        def rollout(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError('deliberate worker failure')
            return super().rollout(**kwargs)
    client = TestClient(create_app(Once()))
    assert client.post('/simulate', json=payload()).status_code == 500
    assert client.post('/simulate', json=payload()).status_code == 200


def test_cancelled_wait_keeps_admission_until_worker_finishes():
    import asyncio
    import httpx
    async def exercise():
        entered, release = threading.Event(), threading.Event()
        class Slow(DevMockClimateEngine):
            def rollout(self, **kwargs):
                entered.set()
                assert release.wait(5)
                return super().rollout(**kwargs)
        app = create_app(Slow())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
            task = asyncio.create_task(client.post('/simulate', json=payload()))
            try:
                for _ in range(100):
                    if entered.is_set():
                        break
                    await asyncio.sleep(.01)
                assert entered.is_set()
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert (await client.post('/simulate', json=payload())).status_code == 503
                assert (await client.post('/health')).status_code == 200
            finally:
                release.set()
            for _ in range(100):
                response = await client.post('/simulate', json=payload())
                if response.status_code == 200:
                    break
                await asyncio.sleep(.01)
            assert response.status_code == 200
    asyncio.run(exercise())


def test_slow_body_timeout_releases_admission():
    import asyncio
    import httpx
    async def exercise():
        async def slow():
            yield b'{'
            await asyncio.sleep(6)
            yield b'}'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(DevMockClimateEngine())), base_url='http://test') as client:
            assert (await client.post('/simulate', content=slow())).status_code == 408
            assert (await client.post('/simulate', json=payload())).status_code == 200
    asyncio.run(exercise())
