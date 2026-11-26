import copy
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest
from fastapi.testclient import TestClient

from product_api.app import create_product_app
from scenarios.manager import ScenarioManager, replay_checksum
from tests.platform.fixtures.mock_engine import DevMockClimateEngine
from tests.platform.fixtures.smoke_data import get_valid_history


def init(client):
    response = client.post('/api/inputs/demo')
    assert response.status_code == 200, response.text
    return response.json()


def test_context_isolation_prime_protection_and_delete():
    app = create_product_app(DevMockClimateEngine())
    a, b = TestClient(app), TestClient(app)
    init(a)
    init(b)
    assert a.cookies['monsoon_context'] != b.cookies['monsoon_context']
    assert a.post('/api/scenarios',json={'scenario_id':'prime','preset_type':'null'}).status_code == 400
    assert a.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'}).status_code == 200
    assert len(a.get('/api/scenarios').json()['scenarios']) == 2
    assert len(b.get('/api/scenarios').json()['scenarios']) == 1
    assert a.delete('/api/context').status_code == 200
    assert a.post('/api/compare',json={}).status_code == 400
    assert len(b.get('/api/scenarios').json()['scenarios']) == 1


@pytest.mark.parametrize('path,body',[
    ('/api/scenarios',[]),('/api/scenarios',{'is_relative':'false'}),
    ('/api/scenarios',{'channel_idx':1.5}),('/api/scenarios',{'scenario_id':'../prime'}),
    ('/api/impact/rainfall',{'user_heavy_threshold':'bad'}),
    ('/api/impact/rainfall',{'region_bounds':{'lat_min':0,'lat_max':0,'lon_min':0,'lon_max':0}}),
    ('/api/compare',{'unexpected':1}),
])
def test_strict_requests_do_not_mutate(path,body):
    c=TestClient(create_product_app(DevMockClimateEngine()))
    init(c)
    before=c.get('/api/scenarios').json()
    assert c.post(path,json=body).status_code == 422
    assert c.get('/api/scenarios').json() == before


def test_export_replay_fresh_run_and_tamper():
    c=TestClient(create_product_app(DevMockClimateEngine()))
    initial=init(c)
    assert c.post('/api/scenarios',json={'scenario_id':'a','preset_type':'bay_warm_ocean'}).status_code == 200
    bundle=c.post('/api/scenarios/export').json()
    assert 'init_states' in bundle
    replay=c.post('/api/scenarios/import',json={'bundle':bundle})
    assert replay.status_code == 200, replay.text
    assert replay.json()['prime_run']['rollout'] == initial['prime_run']['rollout']
    bundle['init_states'][0][0][0][0] += 1
    assert c.post('/api/scenarios/import',json={'bundle':bundle}).status_code == 422
    assert c.post('/api/scenarios/export').status_code == 200


def test_replay_rejects_incompatible_model_even_rechecksummed():
    c=TestClient(create_product_app(DevMockClimateEngine()))
    init(c)
    bundle=c.post('/api/scenarios/export').json()
    bundle['context']['model_hash']='wrong'
    bundle.pop('bundle_hash')
    bundle['bundle_hash']=replay_checksum(bundle)
    assert c.post('/api/scenarios/import',json={'bundle':bundle}).status_code == 422


def test_stale_late_worker_never_current_and_run_retention_bounded():
    entered, release=threading.Event(),threading.Event()
    class Slow(DevMockClimateEngine):
        def rollout(self, **kwargs):
            entered.set()
            assert release.wait(5)
            return super().rollout(**kwargs)
    m=ScenarioManager(Slow())
    m.set_context(get_valid_history(),[0,1],1)
    delta=np.zeros((6,32,36),dtype='f4')
    m.add_or_update_scenario('a','A',delta)
    with ThreadPoolExecutor(1) as pool:
        f=pool.submit(m.execute_scenario,'a')
        assert entered.wait(3)
        changed=delta.copy()
        changed[0]=1
        m.add_or_update_scenario('a','B',changed)
        release.set()
        assert f.result().state == 'stale'
    assert m.get_latest_successful_run('a') is None
    for i in range(25):
        changed[0]=i/100
        m.add_or_update_scenario('a',f'A{i}',changed)
        assert m.execute_scenario('a').state == 'succeeded'
    assert len(m.runs)<=16
    existing=m.execute_scenario('a')
    assert m.execute_scenario('a').run_id == existing.run_id


def test_replay_invalid_request_leaves_context_unchanged():
    c=TestClient(create_product_app(DevMockClimateEngine()))
    init(c)
    token=c.cookies['monsoon_context']
    bundle=c.post('/api/scenarios/export').json()
    invalid=copy.deepcopy(bundle)
    invalid['scenarios']['prime']['delta']=[1]
    invalid.pop('bundle_hash')
    invalid['bundle_hash']=replay_checksum(invalid)
    assert c.post('/api/scenarios/import',json={'bundle':invalid}).status_code == 422
    assert c.cookies['monsoon_context'] == token


def test_context_capacity_and_revision_conflict():
    app=create_product_app(DevMockClimateEngine())
    c=TestClient(app)
    init(c)
    first=c.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'})
    assert first.status_code == 200
    duplicate=c.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'})
    assert duplicate.json()['run']['run_id'] == first.json()['run']['run_id']
    assert c.post('/api/scenarios',json={'scenario_id':'a','preset_type':'bay_warm_ocean'}).status_code == 409
    assert c.post('/api/scenarios',json={'scenario_id':'a','preset_type':'bay_warm_ocean','expected_revision':1}).status_code == 200
    # Separate clients consume separate contexts; replacement keeps one slot.
    others=[TestClient(app) for _ in range(7)]
    for other in others:
        init(other)
    newcomer=TestClient(app)
    assert newcomer.post('/api/inputs/demo').status_code == 503
    assert c.post('/api/inputs/demo').status_code == 200
    assert c.delete('/api/context').status_code == 200
    assert newcomer.post('/api/inputs/demo').status_code == 200


def test_cross_origin_mutation_rejected():
    c=TestClient(create_product_app(DevMockClimateEngine()))
    assert c.post('/api/inputs/demo',headers={'Origin':'https://untrusted.example'}).status_code == 403
