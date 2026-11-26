"""Verify local artifacts and genuine CPU engine; no mock or scientific skill claims."""
import hashlib
import json

from evidence import evidence_path
import platform
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

def main():
    import numpy as np
    import torch
    from jsonschema import Draft202012Validator

    from contracts.engine import validate_rollout
    from inference.engine import load_engine
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    manifest = json.loads((ROOT / 'artifacts/manifest.json').read_text())
    verified = {}
    for kind in ('checkpoint', 'static', 'transforms'):
        path = (ROOT / 'artifacts' / manifest[f'{kind}_path']).resolve()
        if ROOT not in path.parents:
            raise ValueError('Artifact must remain inside repository')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == manifest[f'{kind}_sha256'], kind
        verified[kind] = digest
    t0 = time.perf_counter()
    engine = load_engine(ROOT / 'artifacts', device='cpu')
    load_ms = (time.perf_counter() - t0) * 1000
    meta = engine.metadata()
    schema = json.loads((ROOT / 'contracts/schemas/engine_metadata.json').read_text())
    Draft202012Validator(schema).validate(meta)
    assert not meta.get('is_dev_mock', False)
    assert meta['model_hash'] == verified['checkpoint']
    fixture = json.loads((ROOT / 'demo_inputs/sample_initial_state.json').read_text())
    history = np.asarray(fixture['init_states'], dtype='f4')
    phase = fixture['doy_sincos']
    original = history.copy()
    cases = []
    for steps in (1, 10, 14):
        t0 = time.perf_counter()
        result = engine.rollout(history, phase, steps, None)
        ms = (time.perf_counter() - t0) * 1000
        validate_rollout(result, steps)
        np.testing.assert_array_equal(history, original)
        cases.append({'steps': steps, 'engine_ms': ms, 'shape': list(result.shape)})
    prime = engine.rollout(history, phase, 10, None)
    delta = np.zeros((6, 32, 36), dtype='f4')
    zero = engine.rollout(history, phase, 10, delta)
    np.testing.assert_array_equal(prime, zero)
    np.testing.assert_array_equal(delta, 0)
    shock = delta.copy()
    shock[0, 2:14, 17:29] = 3
    shock[5, 2:14, 17:29] = .15 * history[-1, 5, 2:14, 17:29]
    saved = shock.copy()
    branch = engine.rollout(history, phase, 10, shock)
    validate_rollout(branch, 10)
    np.testing.assert_array_equal(shock, saved)
    np.testing.assert_array_equal(history, original)
    np.testing.assert_array_equal(engine.rollout(history, phase, 10, None), prime)
    assert np.any(branch != prime), 'No response to nonzero shock'
    from fastapi.testclient import TestClient
    from serve import create_app
    client = TestClient(create_app(engine=engine))
    assert client.post('/health').json()['model_name'] == meta['model_name']
    t0 = time.perf_counter()
    response = client.post('/simulate', json={
        'init_states': history.tolist(), 'doy_sincos': phase,
        'steps': 10, 'perturbation': None,
    })
    api_ms = (time.perf_counter() - t0) * 1000
    assert response.status_code == 200, response.text[:200]
    api_output = np.asarray(response.json()['rollout'], dtype='f4')
    validate_rollout(api_output, 10)
    np.testing.assert_array_equal(api_output, prime)
    report = {
        'scope': 'genuine CPU smoke only, not qualification or constrained sandbox evidence',
        'python': platform.python_version(), 'platform': platform.platform(),
        'torch': torch.__version__, 'numpy': np.__version__, 'threads': torch.get_num_threads(),
        'artifact_hashes': verified, 'metadata_schema': 'pass', 'load_ms': load_ms,
        'api_in_process_ms': api_ms, 'api_engine_parity': True,
        'cases': cases, 'null_exact': True, 'input_immutable': True,
        'nonzero_shock_response': True, 'request_order_independent': True,
    }
    target = evidence_path('real_engine_smoke.json')
    target.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
