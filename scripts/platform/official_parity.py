"""Differential checks against already digest-verified pinned official scoring."""
import numpy as np


def check_parity(official):
    from evaluation import official_ref as local
    rng=np.random.default_rng(99)
    history=rng.uniform(1,10,size=(6,32,36)).astype('f4')
    checks=[]
    for name,box in [('warm_ocean',local.BOX_BAY_OF_BENGAL),('monsoon_stall',local.BOX_ARABIAN_SEA)]:
        np.testing.assert_array_equal(local.near_mask(box),official.near_mask(box))
        np.testing.assert_array_equal(local.make_shock(name,history),official.make_shock(name,history,local.STD_DEFAULT))
        checks.append(name+'_tensor_and_mask')
    base=rng.normal(size=(10,6,32,36)).astype('f4')
    branch=base.copy()
    branch[:,:,4:10,19:25]+=.5
    actual=local.causality_checks(base,branch,local.BOX_BAY_OF_BENGAL,local.STD_DEFAULT)
    expected=official.causality_checks(base,branch,official.BOX_BAY_OF_BENGAL,local.STD_DEFAULT)
    for key in ('finite','nonzero','localized','propagates','stable','no_teleport'):
        if actual[key]!=expected[key]:
            raise ValueError(f'Official causality mismatch: {key}')
    for key in ('near_frac_day1','far_frac_max'):
        np.testing.assert_allclose(actual[key],expected[key],rtol=0,atol=1e-6)
    np.testing.assert_allclose(local.causality_points([actual],True),official.causality_points([expected],True))
    checks.append('causality_flags_metrics_points')
    # Strictly >10 mm/day: equality is not a heavy-rain event.
    rain=np.array([9.,10.,11.],dtype='f4')
    np.testing.assert_allclose(local.csi(rain,rain),official.csi(rain,rain))
    if official.csi(np.array([10.]),np.array([11.]))!=0:
        raise ValueError('Official rain threshold semantics changed')
    checks.append('rain_threshold_boundary')
    return {'status':'passed','checks':checks,'scope':'Synthetic differential helper parity; not a held-out skill evaluation'}
