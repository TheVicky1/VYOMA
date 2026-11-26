import base64
import json
import tempfile
from pathlib import Path

import numpy as np
import pytest
import xarray as xr
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from impacts.rainfall import calculate_regional_rainfall_impact, compare_rainfall_impacts
from product_api.app import create_product_app
from tests.platform.fixtures.mock_engine import DevMockClimateEngine


def test_precision_fractions_and_zero_baseline():
    a=np.zeros((1,6,32,36),dtype='f8')
    a[:,0]=295
    a[:,1]=10.0004
    r=calculate_regional_rainfall_impact(a)
    assert r['benchmark_heavy_days']==1
    assert r['cumulative_rainfall_mm']>10
    mask=np.zeros((32,36))
    mask[0,0]=.01
    assert calculate_regional_rainfall_impact(a,mask)['timeseries']['fraction_cells_exceeding_benchmark']==[1.]
    zero=a.copy()
    zero[:,1]=0
    assert compare_rainfall_impacts(calculate_regional_rainfall_impact(zero),r)['percentage_change'] is None
    with pytest.raises(ValueError):
        calculate_regional_rainfall_impact(a,np.full((32,36),2))


def test_real_scientific_report_schema_and_endpoint():
    root=Path(__file__).resolve().parents[2]
    report=json.loads((root/'reports/science/c3a_val_benchmark.json').read_text())
    Draft202012Validator(json.loads((root/'contracts/schemas/scientific_report.json').read_text())).validate(report)
    engine=DevMockClimateEngine()
    original=engine.metadata
    engine.metadata=lambda:{**original(),'model_hash':report['checkpoint_hash']}
    result=TestClient(create_product_app(engine)).get('/api/science-report')
    assert result.status_code==200
    assert result.json()['kind']=='recorded_validation'
    client=TestClient(create_product_app(engine))
    assert client.get('/api/science-report?kind=unsupported').status_code==422
    shocks=client.get('/api/science-report?kind=shocks')
    assert shocks.status_code==200,shocks.text
    assert shocks.json()['kind']=='recorded_shocks'
    assert shocks.json()['report']['checkpoint_hash']==report['checkpoint_hash']


def test_three_day_netcdf_upload_and_preview():
    from contracts.engine import CHANNELS,LATITUDES,LONGITUDES
    root=Path(__file__).resolve().parents[2]
    fixture=json.loads((root/'demo_inputs/sample_initial_state.json').read_text())
    a=np.asarray(fixture['init_states'],dtype='f4')
    ds=xr.Dataset({'data':(('time','channel','lat','lon'),a)},coords={'time':np.array(fixture['provenance']['dates'],dtype='datetime64[ns]'),'channel':CHANNELS,'lat':LATITUDES,'lon':LONGITUDES})
    ds['data'].attrs['units']='t2m K | tp mm/day | u10 m/s | v10 m/s | msl Pa | tcwv kg/m2'
    with tempfile.TemporaryDirectory() as td:
        nc_path = Path(td) / "test.nc"
        ds.to_netcdf(nc_path)
        encoded = base64.b64encode(nc_path.read_bytes()).decode()
    c=TestClient(create_product_app(DevMockClimateEngine()))
    response=c.post('/api/inputs/netcdf',json={'file_b64':encoded,'steps':1})
    assert response.status_code==200,response.text
    preview=c.post('/api/interventions/preview',json={'preset_type':'bay_warm_ocean'})
    assert preview.status_code==200
    assert preview.json()['changed_cells']==144
    assert len(c.get('/api/scenarios').json()['scenarios'])==1


def test_supported_asgi_body_limit_and_cancellation_recovery():
    import asyncio
    import httpx
    async def exercise():
        app=create_product_app(DevMockClimateEngine())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://local') as c:
            async def oversized():
                for _ in range(17):
                    yield b' '*1024*1024
            assert (await c.post('/api/inputs/demo',content=oversized())).status_code==413
            async def stalled():
                yield b'{'
                await asyncio.sleep(20)
            task=asyncio.create_task(c.post('/api/inputs/demo',content=stalled()))
            await asyncio.sleep(.05)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            assert (await c.post('/api/inputs/demo',json={})).status_code==200
    asyncio.run(exercise())


def test_replay_numeric_serialization_invariance():
    from scenarios.manager import replay_checksum
    assert replay_checksum({'x':[1.,0.,-0.]})==replay_checksum({'x':[1,0,0]})
    assert replay_checksum({'x':[True]})!=replay_checksum({'x':[1]})
