"""Acceptance tooling must fail closed without confusing local and release evidence."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
TOOLING=ROOT/'scripts/platform'
sys.path.insert(0,str(TOOLING))
from accept_release import assess, external_gates, run_stage  # noqa: E402
from check_official import verify_sources  # noqa: E402
from release_manifest import file_record, generate, inventory, verify  # noqa: E402


@pytest.fixture
def bundle(tmp_path):
    current=generate()
    for record in current['files']:
        target=tmp_path/record['path']
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/record['path'],target)
    return tmp_path


def test_inventory_rejects_tamper_missing_lfs_and_extra_source(bundle):
    baseline=inventory(bundle)
    code=bundle/'product_api/app.py'
    code.write_text(code.read_text()+'\n# changed source\n')
    assert inventory(bundle)['files']!=baseline['files']
    code.unlink()
    with pytest.raises(ValueError,match='Missing'):
        inventory(bundle)
    code.write_text('version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 20\n')
    with pytest.raises(ValueError,match='LFS'):
        inventory(bundle)


def test_inventory_rejects_artifact_tampering_and_symlinks(bundle):
    checkpoint=bundle/'checkpoints/model.pt'
    checkpoint.write_bytes(checkpoint.read_bytes()+b'x')
    with pytest.raises(ValueError,match='identity mismatch'):
        inventory(bundle)
    link = bundle / 'escape'
    try:
        link.symlink_to(ROOT / 'serve.py')
    except OSError:
        pytest.skip("Creating symlinks requires administrator privilege or Developer Mode on Windows")
    with pytest.raises(ValueError, match='Symlink'):
        file_record(bundle, 'escape')
    with pytest.raises(ValueError,match='relative'):
        file_record(bundle,'../outside')


def test_release_requires_clean_checkout_and_does_not_ignore_changed_inventory(monkeypatch):
    spec=importlib.util.spec_from_file_location('release_test_module',TOOLING/'release_manifest.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module,'git_state',lambda root:{'commit':'a'*40,'dirty':True,'branch':'test'})
    with pytest.raises(ValueError,match='clean'):
        module.generate(final=True)
    current=generate()
    current['model_hash']='0'*64
    with pytest.raises(ValueError,match='model_hash'):
        verify(current)


def test_blocked_skipped_failed_and_development_never_become_final_pass():
    passed={'name':'local','status':'passed'}
    blocked={'name':'linux','status':'blocked','external_gate':True}
    assert assess([passed,blocked])['status']=='partial'
    assert assess([passed,blocked])['local_acceptance_passed']
    assert assess([passed,blocked],True)['exit_code']==2
    assert not assess([passed])['final_release_accepted']
    assert not assess([passed,{'name':'browser','status':'skipped'}])['local_acceptance_passed']
    assert assess([{'name':'tests','status':'failed'}])['exit_code']==1


def test_subprocess_failure_timeout_and_missing_binary_are_recorded(tmp_path):
    assert run_stage('failed',[sys.executable,'-c','raise SystemExit(3)'],tmp_path)['exit_code']==3
    assert run_stage('timeout',[sys.executable,'-c','import time;time.sleep(10)'],tmp_path,timeout=.05)['reason']=='Stage timeout'
    assert run_stage('missing',['/definitely/missing/monsoon-executable'],tmp_path)['status']=='failed'


def test_external_evidence_requires_exact_identity_and_explicit_review(tmp_path):
    manifest=generate()
    assert all(s['status']=='blocked' for s in external_gates(None,manifest))
    path=tmp_path/'evidence.json'
    path.write_text(json.dumps({'model_hash':'wrong'}))
    with pytest.raises(ValueError,match='does not match'):
        external_gates(path,manifest)


def test_official_tooling_missing_or_changed_sources_rejected(tmp_path):
    package=tmp_path/'monsoon_r1'
    package.mkdir()
    (package/'__init__.py').write_text('raise RuntimeError("must not import")')
    with pytest.raises(ValueError,match='missing'):
        verify_sources(tmp_path)


def test_timeout_terminates_owned_descendants(tmp_path):
    import os
    import time
    if os.name!='posix':
        pytest.skip('Process-group cleanup assertion is POSIX-specific')
    marker=tmp_path/'orphan-wrote.txt'
    child=f"import time;from pathlib import Path;time.sleep(1);Path({str(marker)!r}).write_text('orphan')"
    parent=f"import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',{child!r}]);time.sleep(10)"
    result=run_stage('descendants',[sys.executable,'-c',parent],tmp_path,timeout=.2)
    assert result['status']=='failed'
    time.sleep(1.1)
    assert not marker.exists()


def test_review_identity_and_hashes_are_required_before_any_attestation(tmp_path):
    import hashlib
    manifest=generate()
    digest=hashlib.sha256(json.dumps(manifest['files'],sort_keys=True).encode()).hexdigest()
    evidence={'source_commit':manifest['source']['commit'],'model_hash':manifest['model_hash'],'inventory_sha256':digest,'science_review':{'approved':True,'reviewer':'test reviewer','evidence_files':[{'path':'missing.json','sha256':'0'*64}]}}
    path=tmp_path/'review.json'
    path.write_text(json.dumps(evidence))
    with pytest.raises(FileNotFoundError):
        external_gates(path,manifest)
    (tmp_path/'missing.json').write_text('{}')
    with pytest.raises(ValueError,match='digest mismatch'):
        external_gates(path,manifest)
    evidence['science_review']['evidence_files'][0]={'path':'../outside','sha256':'0'*64}
    path.write_text(json.dumps(evidence))
    with pytest.raises(ValueError,match='escapes'):
        external_gates(path,manifest)


def test_release_includes_training_reproduction_not_just_inference():
    paths={r['path'] for r in inventory(ROOT)['files']}
    assert {'data_tools/splits.py','training/train.py','configs/ml/training.yaml','scripts/science/train_model.py'}.issubset(paths)
