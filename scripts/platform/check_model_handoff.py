"""Read-only preflight of a staged model bundle; never promotes or edits artifacts."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from release_manifest import file_record, strict_json  # noqa: E402


def check_bundle(bundle_root):
    from jsonschema import Draft202012Validator
    root=Path(bundle_root).resolve()
    file_record(root,'artifacts/manifest.json')
    metadata=strict_json(root/'artifacts/manifest.json')
    Draft202012Validator(strict_json(ROOT/'contracts/schemas/engine_metadata.json')).validate(metadata)
    if metadata.get('is_dev_mock',False) or metadata['model_hash']!=metadata['checkpoint_sha256']:
        raise ValueError('Genuine matching checkpoint identity required')
    files=[file_record(root,'artifacts/manifest.json'),file_record(root,'demo_inputs/sample_initial_state.json')]
    for kind in ('checkpoint','static','transforms'):
        raw=root/'artifacts'/metadata[f'{kind}_path']
        if any(p.is_symlink() for p in (raw,*raw.parents)):
            raise ValueError('Symlink artifact forbidden')
        path=raw.resolve()
        if not path.is_relative_to(root):
            raise ValueError('Artifact escapes staged bundle')
        record=file_record(root,path.relative_to(root))
        if record['sha256']!=metadata[f'{kind}_sha256']:
            raise ValueError(f'{kind} hash mismatch')
        files.append(record)
    schema=strict_json(ROOT/'contracts/schemas/scientific_report.json')
    for kind in ('val','shock'):
        matching=[]
        for path in sorted((root/'reports/science').glob(f'*_{kind}_benchmark.json')):
            report=strict_json(path)
            if report.get('checkpoint_hash')!=metadata['model_hash']:
                continue
            Draft202012Validator(schema).validate(report)
            counts=report['dataset_split_hashes']
            if counts['window_count_succeeded']<=0 or counts['window_count_total']!=counts['window_count_succeeded']+counts['window_count_failed']:
                raise ValueError('Missing successful or inconsistent scientific windows')
            matching.append(file_record(root,path.relative_to(root)))
        if not matching:
            raise ValueError(f'Missing matching {kind} report')
        files.extend(matching)
    if sum(f['bytes'] for f in files)>=2_000_000_000:
        raise ValueError('Staged bundle reaches conservative 2 GB ceiling')
    return metadata,files


def smoke_bundle(root,metadata):
    import numpy as np
    import torch
    from contracts.engine import decode_array,validate_phase,validate_rollout
    from inference.engine import load_engine
    from serve import validate_metadata
    torch.set_num_threads(4)
    engine=load_engine(Path(root)/'artifacts',device='cpu')
    loaded=validate_metadata(engine)
    for key in ('model_hash','transform_version','grid_hash'):
        if loaded[key]!=metadata[key]:
            raise ValueError('Loaded engine identity mismatch')
    fixture=strict_json(Path(root)/'demo_inputs/sample_initial_state.json')
    history=decode_array(fixture['init_states'],(3,6,32,36),'init_states')
    phase=validate_phase(fixture['doy_sincos'])
    initial=history.copy()
    prime=None
    for steps in (1,10,14):
        output=engine.rollout(history,phase,steps,None)
        validate_rollout(output,steps)
        np.testing.assert_array_equal(history,initial)
        if steps==10:
            prime=output.copy()
    zero=np.zeros((6,32,36),dtype='f4')
    np.testing.assert_array_equal(engine.rollout(history,phase,10,zero),prime)
    np.testing.assert_array_equal(zero,0)
    shock=zero.copy()
    shock[0,2:14,17:29]=3
    saved=shock.copy()
    branch=engine.rollout(history,phase,10,shock)
    validate_rollout(branch,10)
    if np.array_equal(branch,prime):
        raise ValueError('Nonzero intervention produced no response')
    np.testing.assert_array_equal(shock,saved)
    np.testing.assert_array_equal(history,initial)
    np.testing.assert_array_equal(engine.rollout(history,phase,10,None),prime)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    root=args.bundle_root.resolve()
    output=args.output.resolve()
    if output.is_relative_to(root) or output.exists():
        parser.error('Use a new output file outside the staged bundle')
    result={'status':'failed','scope':'Read-only artifact/integration preflight; not scientific qualification or promotion'}
    try:
        metadata,before=check_bundle(root)
        result.update(model_hash=metadata['model_hash'],files=before)
        smoke_bundle(root,metadata)
        _,after=check_bundle(root)
        if before!=after:
            raise ValueError('Staged bundle changed during preflight')
        result.update(status='passed',horizons=[1,10,14],zero_shock_exact=True,request_isolation=True,input_immutable=True,nonzero_response=True)
    except Exception as exc:
        result['reason']=str(exc) or type(exc).__name__
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as evidence:
        evidence.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'model_hash':result.get('model_hash'),'reason':result.get('reason')}))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    sys.exit(main())
