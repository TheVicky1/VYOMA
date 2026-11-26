"""Strict product shape/type checks before state mutation."""
import math
import re


def validate_product_body(path, body):
    if not isinstance(body, dict):
        raise ValueError('Request must be an object')
    fields = {
        '/api/inputs/demo': {'steps'},
        '/api/inputs/netcdf': {'file_b64','steps'},
        '/api/interventions/preview': {'scenario_id','name','preset_type','lat_min','lat_max','lon_min','lon_max','channel_idx','delta_val','is_relative'},
        '/api/inputs/validate': {'init_states','doy_sincos','steps','observed_dates','provenance'},
        '/api/scenarios': {'scenario_id','name','preset_type','lat_min','lat_max','lon_min','lon_max','channel_idx','delta_val','is_relative','expected_revision'},
        '/api/compare': {'alternate_id','prime_id'},
        '/api/impact/rainfall': {'scenario_id','compare_with_prime','user_heavy_threshold','region_bounds'},
        '/api/scenarios/export': set(),
        '/api/scenarios/import': {'bundle'},
    }
    if re.fullmatch(r"/api/scenarios/[A-Za-z0-9_-]{1,64}/run",path):
        fields[path] = {"expected_revision", "force"}
    if path in fields and set(body) - fields[path]:
        raise ValueError('Unknown request field')
    for key in ('scenario_id','alternate_id','prime_id'):
        if key in body and (not isinstance(body[key], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', body[key])):
            raise ValueError('Invalid scenario identifier')
    if 'name' in body and (not isinstance(body['name'],str) or not 1 <= len(body['name'].strip()) <= 100):
        raise ValueError('Invalid name')
    for key in ('is_relative','compare_with_prime','force'):
        if key in body and type(body[key]) is not bool:
            raise ValueError('Boolean required')
    for key in ('channel_idx','expected_revision'):
        if key in body and (type(body[key]) is not int or body[key] < (0 if key=='channel_idx' else 1) or (key=='channel_idx' and body[key]>5)):
            raise ValueError('Invalid integer parameter')
    for key in ('lat_min','lat_max','lon_min','lon_max','delta_val','user_heavy_threshold'):
        if key in body and (type(body[key]) not in (int,float) or not math.isfinite(body[key])):
            raise ValueError('Finite number required')
    if 'user_heavy_threshold' in body and body['user_heavy_threshold'] < 0:
        raise ValueError('Negative rainfall threshold')
    if 'region_bounds' in body:
        bounds=body['region_bounds']
        if not isinstance(bounds,dict) or set(bounds)!={'lat_min','lat_max','lon_min','lon_max'}:
            raise ValueError('Invalid region bounds')
        validate_product_body('/bounds',bounds)
        check_bounds(bounds)
    if body.get('preset_type') == 'custom':
        check_bounds({k:body.get(k,v) for k,v in [('lat_min',10),('lat_max',20),('lon_min',75),('lon_max',85)]})
    if 'provenance' in body and (not isinstance(body['provenance'],str) or len(body['provenance'])>500):
        raise ValueError('Invalid provenance')
    if 'observed_dates' in body:
        from datetime import date
        dates=body['observed_dates']
        if not isinstance(dates,list) or len(dates)!=3 or any(not isinstance(d,str) for d in dates):
            raise ValueError('Three ISO dates required')
        parsed=[date.fromisoformat(d) for d in dates]
        if any((parsed[i+1]-parsed[i]).days!=1 for i in (0,1)):
            raise ValueError('Dates must be consecutive')


def check_bounds(b):
    if not (6<=b['lat_min']<=b['lat_max']<=38 and 65<=b['lon_min']<=b['lon_max']<=101):
        raise ValueError('Region outside grid or reversed')
    if not any(b['lat_min']<=6.5+i<=b['lat_max'] for i in range(32)) or not any(b['lon_min']<=65.5+i<=b['lon_max'] for i in range(36)):
        raise ValueError('Region contains no grid centres')
