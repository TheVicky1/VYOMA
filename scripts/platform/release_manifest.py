"""Generate/verify a content-addressed release inventory; never qualifies science."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OFFICIAL_COMMIT='689c8798bbff7f318a1e74878a6985abc646080a'
SOURCE_DIRS=('contracts','inference','models','product_api','scenarios','impacts','dashboard','training','data_tools','evaluation','configs','tests','scripts/platform','scripts/science','requirements','docs')
ROOT_FILES=('serve.py','pyproject.toml','requirements.txt','README.md','LICENSE','NOTICE','HARSHITA_TASKS.md','VICKY_TASKS.md','.gitignore','.gitattributes')


def strict_json(path):
    def reject(value):
        raise ValueError(f'Nonfinite JSON constant: {value}')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    return json.loads(Path(path).read_text(),parse_constant=reject,object_pairs_hook=unique)


def file_record(root,relative):
    relative=Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Inventory paths must be repository-relative')
    path=root/relative
    if any(p.is_symlink() for p in [path,*path.parents] if p!=root.parent):
        # Resolve containment as well; repository symlinks are deliberately unsupported.
        raise ValueError(f'Symlink is not a release file: {relative}')
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'Missing or external release file: {relative}')
    digest=hashlib.sha256()
    with path.open('rb') as source:
        start=source.read(256)
        if start.startswith(b'version https://git-lfs.github.com/spec/v1'):
            raise ValueError(f'Unresolved Git LFS pointer: {relative}')
        digest.update(start)
        for chunk in iter(lambda:source.read(1024*1024),b''):
            digest.update(chunk)
    return {'path':relative.as_posix(),'bytes':path.stat().st_size,'sha256':digest.hexdigest()}


def git_state(root):
    def git(*args):
        return subprocess.check_output(['git','-c',f'safe.directory={root}','-C',str(root),*args],text=True).strip()
    return {'commit':git('rev-parse','HEAD'),'dirty':bool(git('status','--porcelain','--untracked-files=normal')),'branch':git('branch','--show-current')}


def environment():
    return {'python':platform.python_version(),'system':platform.platform(),'machine':platform.machine(),'packages':dict(sorted((d.metadata['Name'].lower(),d.version) for d in importlib.metadata.distributions() if d.metadata['Name']))}


def inventory(root):
    from jsonschema import Draft202012Validator
    manifest=strict_json(root/'artifacts/manifest.json')
    Draft202012Validator(strict_json(root/'contracts/schemas/engine_metadata.json')).validate(manifest)
    if manifest.get('is_dev_mock',False):
        raise ValueError('Development model forbidden in release')
    paths={'artifacts/manifest.json','demo_inputs/sample_initial_state.json'}
    required=('serve.py','pyproject.toml','requirements.txt','README.md','inference/engine.py','inference/transforms.py','models/transition.py','product_api/app.py','product_api/simulation_client.py','dashboard/serve_dashboard.py','dashboard/static/index.html','contracts/engine.py','scenarios/manager.py','impacts/rainfall.py','data_tools/audit.py','training/train.py','evaluation/benchmark.py','scripts/science/train_model.py','configs/ml/training.yaml')
    for name in required:
        file_record(root,name)
        paths.add(name)
    for kind in ('checkpoint','static','transforms'):
        original=root/'artifacts'/manifest[f'{kind}_path']
        if any(p.is_symlink() for p in (original,*original.parents)):
            raise ValueError('Symlink artifact is forbidden')
        path=original.resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError('Artifact escapes repository')
        relative=path.relative_to(root.resolve())
        record=file_record(root,relative)
        if record['sha256']!=manifest[f'{kind}_sha256']:
            raise ValueError(f'{kind} artifact identity mismatch')
        paths.add(relative.as_posix())
    if manifest['model_hash']!=manifest['checkpoint_sha256']:
        raise ValueError('Model/checkpoint mismatch')
    for review in ('reports/science/c6a_final_candidate_decision.md','reports/science/final_model_research_audit.md','reports/science/c6a_v4_comparison.json'):
        if (root/review).is_file():
            paths.add(review)
    for training in (root/'reports/science').glob('*training_log.json'):
        training_record=strict_json(training)
        if isinstance(training_record,dict) and training_record.get('checkpoint_sha256')==manifest['model_hash']:
            paths.add(training.relative_to(root).as_posix())
    report_paths=[]
    schema=strict_json(root/'contracts/schemas/scientific_report.json')
    for suffix in ('val','shock'):
        compatible=[]
        for path in sorted((root/'reports/science').glob(f'*_{suffix}_benchmark.json')):
            report=strict_json(path)
            if report.get('checkpoint_hash')!=manifest['model_hash']:
                continue
            Draft202012Validator(schema).validate(report)
            counts=report['dataset_split_hashes']
            if counts['window_count_total']!=counts['window_count_succeeded']+counts['window_count_failed']:
                raise ValueError('Inconsistent report window counts')
            compatible.append(path.relative_to(root).as_posix())
        if not compatible:
            raise ValueError(f'Missing compatible {suffix} report')
        report_paths.extend(compatible)
        paths.update(compatible)
    for directory in SOURCE_DIRS:
        for path in (root/directory).rglob('*'):
            if any(x in path.parts for x in ('__pycache__','.pytest_cache','node_modules','.venv')):
                continue
            if path.is_symlink():
                raise ValueError(f'Symlink in release source: {path}')
            if path.is_file() and path.suffix not in ('.pyc','.pyo'):
                paths.add(path.relative_to(root).as_posix())
    for name in ROOT_FILES:
        if (root/name).exists():
            paths.add(name)
    # Workflow and source requirements are included, not just serving files.
    for directory in ('.github/workflows','docs/monsoon-audit'):
        paths.update(p.relative_to(root).as_posix() for p in (root/directory).rglob('*') if p.is_file())
    files=[file_record(root,path) for path in sorted(paths)]
    total=sum(f['bytes'] for f in files)
    if total>=2_000_000_000:
        raise ValueError('Required bundle reaches conservative 2 GB ceiling')
    return {'engine_metadata':manifest,'model_hash':manifest['model_hash'],'transform_version':manifest['transform_version'],'grid_hash':manifest['grid_hash'],'engine_schema_version':manifest['schema_version'],'reports':report_paths,'files':files,'total_required_bytes':total}


def generate(root=ROOT,final=False):
    root=Path(root).resolve()
    state=git_state(root)
    if final and state['dirty']:
        raise ValueError('Final release requires a clean committed checkout')
    if final and any(not (root/name).is_file() for name in ('LICENSE','NOTICE')):
        raise ValueError('Final release needs author-reviewed LICENSE and NOTICE')
    return {'release_schema_version':'1.0.0','mode':'final' if final else 'development','source':state,'official_tooling_commit':OFFICIAL_COMMIT,'environment':environment(),**inventory(root)}


def verify(record,root=ROOT,final=False):
    root=Path(root).resolve()
    if record.get('release_schema_version')!='1.0.0':
        raise ValueError('Unsupported release manifest')
    current=generate(root,final=final)
    for key in ('source','official_tooling_commit','model_hash','transform_version','grid_hash','engine_schema_version','reports','files','total_required_bytes','environment','engine_metadata'):
        if current[key]!=record.get(key):
            raise ValueError(f'Release inventory changed: {key}')
    if final and record.get('mode')!='final':
        raise ValueError('Development manifest cannot certify final release')
    return current


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['generate','verify'])
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--final',action='store_true')
    args=parser.parse_args()
    if args.action=='verify':
        result=verify(strict_json(args.manifest),final=args.final)
    else:
        result=generate(final=args.final)
        args.manifest.parent.mkdir(parents=True,exist_ok=True)
        args.manifest.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'verified':True,'mode':result['mode'],'model_hash':result['model_hash'],'files':len(result['files']),'bytes':result['total_required_bytes']}))


if __name__=='__main__':
    main()
