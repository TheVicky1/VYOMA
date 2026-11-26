"""Post-merge origin policy and scientifically selected production identity."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from product_api.app import create_product_app
from product_api.origins import frontend_origins
from tests.platform.fixtures.mock_engine import DevMockClimateEngine


@pytest.mark.parametrize('value',['*','http://*.example.com','null','http://localhost:5173/path','http://user:secret@localhost:5173','http://localhost:bad','http://localhost:5173,'])
def test_invalid_origin_configuration_fails_startup(value):
    with pytest.raises(ValueError):
        frontend_origins(value)


def test_configured_origin_preflight_and_context_continuity(monkeypatch):
    origin='http://localhost:5173'
    monkeypatch.setenv('MONSOON_CORS_ORIGINS',origin)
    app=create_product_app(DevMockClimateEngine())
    c=TestClient(app)
    preflight=c.options('/api/inputs/demo',headers={'Origin':origin,'Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type,x-context-id'})
    assert preflight.status_code==200
    assert preflight.headers['access-control-allow-origin']==origin
    response=c.post('/api/inputs/demo',json={'steps':1},headers={'Origin':origin})
    assert response.status_code==200,response.text
    assert response.headers['access-control-allow-origin']==origin
    assert 'X-Context-ID' in response.headers['access-control-expose-headers']
    token=response.headers['X-Context-ID']
    separate=TestClient(app)  # No cookies: cross-origin clients use the explicit capability.
    assert separate.get('/api/context',headers={'Origin':origin,'X-Context-ID':token}).status_code==200
    assert separate.post('/api/scenarios',json={'scenario_id':'a','preset_type':'null'},headers={'Origin':origin,'X-Context-ID':token}).status_code==200
    assert separate.get('/api/context',headers={'Origin':'https://untrusted.example','X-Context-ID':token}).status_code==403


def test_default_origin_policy_has_no_wildcard(monkeypatch):
    monkeypatch.delenv('MONSOON_CORS_ORIGINS',raising=False)
    client=TestClient(create_product_app(DevMockClimateEngine()))
    result=client.options('/api/inputs/demo',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'POST'})
    assert result.status_code==403
    result=client.get('/api/metadata',headers={'Origin':'http://localhost:8080'})
    assert result.headers['access-control-allow-origin']=='http://localhost:8080'


def test_retained_production_candidate_matches_scientific_decision():
    root=Path(__file__).resolve().parents[2]
    decision=(root/'reports/science/c6a_final_candidate_decision.md').read_text()
    metadata=json.loads((root/'artifacts/manifest.json').read_text())
    assert 'RETAIN C3-A' in decision
    assert metadata['architecture']['name']=='MonsoonResCNN'
    assert metadata['model_hash']=='502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8'
