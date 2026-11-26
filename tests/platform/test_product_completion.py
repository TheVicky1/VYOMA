"""Regression coverage for product lifecycle completion; mock tests are not science evidence."""
import json
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from impacts.rainfall import calculate_regional_rainfall_impact
from product_api.app import create_product_app
from tests.platform.fixtures.mock_engine import DevMockClimateEngine


def initialized():
    engine=DevMockClimateEngine()
    client=TestClient(create_product_app(engine))
    fixture=json.loads((Path(__file__).resolve().parents[2]/'demo_inputs/sample_initial_state.json').read_text())
    response=client.post('/api/inputs/validate',json={**{k:fixture[k] for k in ('init_states','doy_sincos')},'steps':1})
    assert response.status_code==200,response.text
    return engine,client,response.json()


def test_rerun_revision_cache_force_status_and_failed_output_recovery():
    engine,c,data=initialized()
    prime=data['prime_run']['run_id']
    body={'expected_revision':1}
    cached=c.post('/api/scenarios/prime/run',json=body)
    assert cached.status_code==200,cached.text
    assert cached.json()['reused'] and cached.json()['run']['run_id']==prime
    forced=c.post('/api/scenarios/prime/run',json={**body,'force':True})
    assert forced.status_code==200 and not forced.json()['reused']
    assert forced.json()['run']['run_id']!=prime
    assert c.get('/api/runs/'+prime).json()['state']=='succeeded'
    assert c.post('/api/scenarios/prime/run',json={'expected_revision':2}).status_code==409
    assert c.post('/api/scenarios/prime/run',json={**body,'force':'true'}).status_code==422
    original=engine.rollout
    def fail(**kwargs):
        raise RuntimeError('private detail')
    engine.rollout=fail
    response=c.post('/api/scenarios/prime/run',json={**body,'force':True})
    assert response.status_code==502 and 'private detail' not in response.text
    assert c.get('/api/scenarios').json()['scenarios'][0]['latest_run']['state']=='failed'
    assert c.post('/api/impact/rainfall',json={'scenario_id':'prime'}).status_code>=400
    engine.rollout=original
    assert c.post('/api/scenarios/prime/run',json=body).status_code==200
    other=TestClient(create_product_app(engine))
    assert other.get('/api/runs/'+prime).status_code==404


def test_live_health_failure_summary_and_delete():
    engine,c,_=initialized()
    assert c.get('/api/context').json()['history_summary']['shape']==[3,6,32,36]
    engine.check_ready=lambda:False
    assert c.get('/api/health').json()['status']=='busy'
    def fail():
        raise RuntimeError('private credentials')
    engine.check_ready=fail
    response=c.get('/api/health')
    assert response.status_code==503 and 'private credentials' not in response.text
    assert c.delete('/api/context').status_code==200
    assert c.get('/api/context').status_code==404


def test_streak_thresholds_and_temperature_exposure():
    values=np.zeros((7,6,32,36))
    values[:,0]=309
    values[:,1]=np.array([0,0,1,11,12,10,0])[:,None,None]
    result=calculate_regional_rainfall_impact(values)
    assert result['longest_low_rain_streak_days']==2
    assert result['longest_heavy_rain_streak_days']==2
    assert result['daily_mean_temperature_above_35C_days']==7


def test_atomic_context_replacement_does_not_exhaust_capacity():
    _,c,_=initialized()
    for _ in range(10):
        response=c.post('/api/inputs/demo',json={'steps':1})
        assert response.status_code==200,response.text
    previous=c.get('/api/context').json()['context']['context_hash']
    assert c.post('/api/inputs/validate',json={'init_states':[],'doy_sincos':[0,1],'steps':1}).status_code==422
    assert c.get('/api/context').json()['context']['context_hash']==previous


def test_expiry_restart_and_eviction_require_explicit_recovery(monkeypatch):
    import importlib
    from types import SimpleNamespace
    module=importlib.import_module('product_api.app')
    clock=[100.]
    monkeypatch.setattr(module,'time',SimpleNamespace(monotonic=lambda:clock[0]))
    engine,c,_=initialized()
    token=c.cookies['monsoon_context']
    clock[0]+=1801
    assert c.get('/api/context').status_code==404
    assert c.post('/api/inputs/demo',json={'steps':1}).status_code==200
    oldest=c.post('/api/scenarios/prime/run',json={'expected_revision':1,'force':True}).json()['run']['run_id']
    for _ in range(17):
        assert c.post('/api/scenarios/prime/run',json={'expected_revision':1,'force':True}).status_code==200
    assert c.get('/api/runs/'+oldest).status_code==404
    restarted=TestClient(create_product_app(engine))
    assert restarted.get('/api/context',headers={'X-Context-ID':token}).status_code==404
    assert restarted.post('/api/inputs/demo',json={'steps':1},headers={'X-Context-ID':token}).status_code==200


def test_product_concurrent_clients_reject_overlap_and_recover():
    from concurrent.futures import ThreadPoolExecutor
    import threading
    engine=DevMockClimateEngine()
    app=create_product_app(engine)
    first,second=TestClient(app),TestClient(app)
    for client in (first,second):
        assert client.post('/api/inputs/demo',json={'steps':1}).status_code==200
    original=engine.rollout
    entered,release=threading.Event(),threading.Event()
    def blocking(**kwargs):
        entered.set()
        if not release.wait(5):
            raise RuntimeError('Test release timeout')
        return original(**kwargs)
    engine.rollout=blocking
    with ThreadPoolExecutor(1) as pool:
        future=pool.submit(first.post,'/api/scenarios',json={'scenario_id':'a','preset_type':'null'})
        try:
            assert entered.wait(3)
            assert second.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'}).status_code==503
            assert second.get('/api/health').status_code==200
        finally:
            release.set()
        assert future.result().status_code==200
    assert second.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'}).status_code==200
