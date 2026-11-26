"""Verify the declared bundle runs from a fresh export, without research assets.

This is filesystem/HTTP portability evidence, not a clean Git clone, a Linux
sandbox, network isolation or a constrained-hardware claim.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from evidence import evidence_path
from release_manifest import ROOT,inventory,file_record


def main():
    original=inventory(ROOT)
    with tempfile.TemporaryDirectory(prefix='monsoon-export-') as temporary:
        exported=(Path(temporary)/'repo').resolve()
        exported.mkdir()
        for record in original['files']:
            target=exported/record['path']
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/record['path'],target)
            if file_record(exported,record['path'])!=record:
                raise ValueError('Export differs from verified source')
        env=dict(os.environ,PYTHONPATH=str(exported),PYTHONDONTWRITEBYTECODE='1',MONSOON_EVIDENCE_DIR=str(evidence_path('exported_product_http.json').parent/'exported-http'))
        probe="""from pathlib import Path
import sys
import serve,product_api.app,inference.engine,dashboard.serve_dashboard
root=Path.cwd().resolve()
prefixes=('serve','contracts','product_api','inference','models','scenarios','impacts','dashboard')
for name,module in list(sys.modules.items()):
    if any(name==p or name.startswith(p+'.') for p in prefixes):
        path=getattr(module,'__file__',None)
        if path and not Path(path).resolve().is_relative_to(root):
            raise RuntimeError('Module escaped exported source: '+name)
print('Runtime module origins verified inside fresh export')
"""
        checked=subprocess.run([sys.executable,'-c',probe],cwd=exported,env=env,capture_output=True,text=True,timeout=60)
        if checked.returncode:
            raise RuntimeError(checked.stdout+checked.stderr)
        tested=subprocess.run([sys.executable,str(exported/'scripts/platform/check_product_http.py')],cwd=exported,env=env,capture_output=True,text=True,timeout=120)
        evidence_path('exported_bundle_http.log').write_text(tested.stdout+tested.stderr)
        if tested.returncode:
            raise RuntimeError('Fresh exported bundle HTTP failed; inspect evidence')
        if inventory(ROOT)['files']!=original['files']:
            raise ValueError('Original bundle changed during fresh-export verification')
        report={'status':'passed','scope':__doc__,'model_hash':original['model_hash'],'exported_files':len(original['files']),'runtime_module_origins':'inside_export','fresh_export_genuine_product_http':True,'research_candidate_checkpoints_excluded':not (exported/'checkpoints/candidates').exists()}
        evidence_path('exported_bundle.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
