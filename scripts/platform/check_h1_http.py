"""Run genuine standalone server from another cwd and test real loopback HTTP."""
import json

from evidence import evidence_path
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx

ROOT = Path(__file__).resolve().parents[2]


def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    with tempfile.TemporaryFile() as log:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', MONSOON_DEV_MOCK='1')
        process = subprocess.Popen([sys.executable, str(ROOT / 'serve.py'), '--host', '127.0.0.1', '--port', str(port)], cwd='/tmp', env=env, stdout=log, stderr=log)
        started = time.perf_counter()
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=5, trust_env=False) as client:
                for _ in range(120):
                    if process.poll() is not None:
                        log.seek(0)
                        raise RuntimeError(log.read().decode()[-4000:])
                    try:
                        health = client.post('/health')
                        if health.status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(.25)
                else:
                    raise RuntimeError('Readiness deadline exceeded')
                assert 'mock' not in health.json()['model_name'].lower()
                readiness = time.perf_counter() - started
                fixture = json.loads((ROOT / 'demo_inputs/sample_initial_state.json').read_text())
                times, bodies = [], []
                for steps in (1, 10, 14, 10):
                    payload = {key: fixture[key] for key in ('init_states', 'doy_sincos')}
                    payload.update(steps=steps, perturbation=None)
                    before = time.perf_counter()
                    response = client.post('/simulate', json=payload)
                    elapsed = time.perf_counter() - before
                    assert response.status_code == 200, response.text[:200]
                    assert len(response.json()['rollout']) == steps
                    assert elapsed < 5
                    assert len(response.content) < 80 * 1024 * 1024
                    times.append({'steps': steps, 'wall_ms': elapsed * 1000, 'response_bytes': len(response.content)})
                    if steps == 10:
                        bodies.append(response.json()['rollout'])
                assert bodies[0] == bodies[1]
                assert client.post('/simulate/', json={}).status_code == 404
                report = {'readiness_s': readiness, 'model_name': health.json()['model_name'], 'cwd': '/tmp', 'environment_mock_override_ignored': True, 'requests': times, 'repeat_exact': True, 'scope': 'local macOS socket smoke, not Linux constrained sandbox'}
                (evidence_path('h1_http_smoke.json')).write_text(json.dumps(report, indent=2) + '\n')
                print(json.dumps(report, indent=2))
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == '__main__':
    main()
