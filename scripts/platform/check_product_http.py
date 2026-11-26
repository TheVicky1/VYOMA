"""Two-service genuine local HTTP integration; not browser acceptance."""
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


def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait(client, route, method='GET'):
    for _ in range(120):
        try:
            response = client.request(method, route)
            if response.status_code == 200:
                return response.json()
        except httpx.HTTPError:
            pass
        time.sleep(.25)
    raise RuntimeError(f'Service not ready: {route}')


def main():
    official_port, product_port = port(), port()
    processes = []
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(ROOT), MONSOON_CORS_ORIGINS='http://localhost:5173')
    with tempfile.TemporaryFile() as log:
        try:
            processes.append(subprocess.Popen([sys.executable, str(ROOT/'serve.py'), '--host','127.0.0.1','--port',str(official_port),'--artifacts',str(ROOT/'artifacts')], cwd='/tmp',env=env,stdout=log,stderr=log))
            with httpx.Client(base_url=f'http://127.0.0.1:{official_port}',timeout=10,trust_env=False) as official:
                wait(official,'/health','POST')
                processes.append(subprocess.Popen([sys.executable,'-m','dashboard.serve_dashboard','--port',str(product_port),'--simulation-url',f'http://127.0.0.1:{official_port}'],cwd=ROOT,env=env,stdout=log,stderr=log))
                with httpx.Client(base_url=f'http://127.0.0.1:{product_port}',timeout=20,trust_env=False) as product:
                    meta = wait(product,'/api/metadata')
                    origin='http://localhost:5173'
                    preflight=product.options('/api/inputs/validate',headers={'Origin':origin,'Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type,x-context-id'})
                    assert preflight.status_code==200 and preflight.headers['access-control-allow-origin']==origin
                    fixture = json.loads((ROOT/'demo_inputs/sample_initial_state.json').read_text())
                    payload = {k:fixture[k] for k in ('init_states','doy_sincos')}
                    payload['steps'] = 10
                    response = product.post('/api/inputs/validate',json=payload,headers={'Origin':origin})
                    assert response.status_code == 200, response.text[:300]
                    assert response.headers['access-control-allow-origin']==origin
                    token=response.headers['X-Context-ID']
                    with httpx.Client(base_url=product.base_url,timeout=20,trust_env=False) as separate:
                        assert separate.get('/api/context',headers={'Origin':origin,'X-Context-ID':token}).status_code==200
                        assert separate.get('/api/context',headers={'Origin':'https://untrusted.example','X-Context-ID':token}).status_code==403
                    prime = response.json()['prime_run']['rollout']
                    direct = official.post('/simulate',json={**payload,'perturbation':None})
                    assert direct.status_code == 200
                    assert prime == direct.json()['rollout']
                    alt = product.post('/api/scenarios',json={'scenario_id':'test-bay','preset_type':'bay_warm_ocean'})
                    assert alt.status_code == 200 and alt.json()['run']['state'] == 'succeeded'
                    comparison = product.post('/api/compare',json={'alternate_id':'test-bay'})
                    assert comparison.status_code == 200
                    impact = product.post('/api/impact/rainfall',json={'scenario_id':'test-bay','compare_with_prime':True})
                    assert impact.status_code == 200
                    exported = product.post('/api/scenarios/export')
                    assert exported.status_code == 200
                    replay = product.post('/api/scenarios/import', json={'bundle': exported.json()})
                    assert replay.status_code == 200, replay.text[:300]
                    assert replay.json()['prime_run']['rollout'] == prime
                    rejected = product.post('/api/scenarios', json={'scenario_id': 'prime', 'preset_type': 'null'})
                    assert rejected.status_code == 400
                    processes[0].terminate()
                    processes[0].wait(timeout=5)
                    assert product.get('/api/health').status_code==503
                    failed = product.post('/api/scenarios',json={'scenario_id':'test-offline','preset_type':'null'})
                    assert failed.status_code == 502
                    report = {'genuine_two_service_http':True,'configured_origin_preflight_and_request':True,'explicit_context_without_cookies':True,'untrusted_origin_rejected':True,'live_health_detects_upstream_loss':True,'model_hash':meta['model']['model_hash'], 'prime_exact_api_parity':True,'export_replay_exact':True,'prime_protected':True,'alternate_compare_impact':True,'upstream_unavailable_returns_502':True,'scope':'API end-to-end only; no browser/UI acceptance'}
                    (evidence_path('product_http_smoke.json')).write_text(json.dumps(report,indent=2)+'\n')
                    print(json.dumps(report,indent=2))
        except Exception:
            log.seek(0)
            print(log.read().decode()[-5000:])
            raise
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == '__main__':
    main()
