"""Candidate bundle validation is read-only and fails closed before promotion."""
import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/platform'))
from check_model_handoff import check_bundle  # noqa: E402


@pytest.fixture
def staged(tmp_path):
    manifest=json.loads((ROOT/'artifacts/manifest.json').read_text())
    paths=['artifacts/manifest.json','demo_inputs/sample_initial_state.json']
    paths.extend((ROOT/'artifacts'/manifest[f'{kind}_path']).resolve().relative_to(ROOT).as_posix() for kind in ('checkpoint','static','transforms'))
    for name in ('val','shock'):
        paths.extend(p.relative_to(ROOT).as_posix() for p in (ROOT/'reports/science').glob(f'*_{name}_benchmark.json') if json.loads(p.read_text()).get('checkpoint_hash')==manifest['model_hash'])
    for relative in paths:
        target=tmp_path/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/relative,target)
    return tmp_path


def test_bundle_inventory_does_not_change_staged_files(staged):
    before={p.relative_to(staged):p.read_bytes() for p in staged.rglob('*') if p.is_file()}
    metadata,records=check_bundle(staged)
    assert metadata['model_hash']==metadata['checkpoint_sha256']
    assert len(records)>=7
    assert before=={p.relative_to(staged):p.read_bytes() for p in staged.rglob('*') if p.is_file()}


def test_mismatched_weights_rejected(staged):
    (staged/'checkpoints/model.pt').write_bytes(b'incorrect checkpoint')
    with pytest.raises(ValueError,match='hash mismatch'):
        check_bundle(staged)


def test_missing_report_and_escaping_artifact_rejected(staged):
    for path in (staged/'reports/science').glob('*_shock_benchmark.json'):
        path.unlink()
    with pytest.raises(ValueError,match='Missing matching shock'):
        check_bundle(staged)
    manifest_path=staged/'artifacts/manifest.json'
    manifest=json.loads(manifest_path.read_text())
    manifest['checkpoint_path']='../../outside.pt'
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='escapes'):
        check_bundle(staged)


def test_marketing_inventory_drops_missing_pages_and_updates_content_hash(tmp_path):
    from refresh_marketing_manifest import build_manifest
    (tmp_path/'index.html').write_text('<h1>Actual page</h1>')
    (tmp_path/'styles.css').write_text('body { color: white; }')
    (tmp_path/'marketing-manifest.json').write_text(json.dumps({'pages':['index.html','removed.html'],'files':[]}))
    initial=build_manifest(tmp_path)
    assert initial['pages']==['index.html']
    assert initial['fileCount']==2
    (tmp_path/'styles.css').write_text('body { color: blue; }')
    changed=build_manifest(tmp_path)
    assert initial['files']!=changed['files']
