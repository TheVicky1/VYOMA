"""Run digest-verified, unchanged official validator and scanner locally."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import httpx

from check_product_http import ROOT, port, wait

sys.path.insert(0,str(ROOT))


def verify_sources(directory):
    record=json.loads(Path(__file__).with_name('official_sources.json').read_text())
    package=Path(directory)/'monsoon_r1'
    if package.is_symlink():
        raise ValueError('Official package must not be a symlink')
    if {p.name for p in package.glob('*.py')}!=set(record['sha256']):
        raise ValueError('Unexpected or missing official source module')
    for name,expected in record['sha256'].items():
        path=package/name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Official source identity mismatch: {name}')
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--official-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    source=verify_sources(args.official_dir)
    args.output.mkdir(parents=True,exist_ok=True)
    server=None
    env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(args.official_dir.resolve()),str(ROOT)]),PYTHONDONTWRITEBYTECODE='1')
    try:
        with tempfile.TemporaryFile() as log:
            server_port=port()
            server=subprocess.Popen([sys.executable,str(ROOT/'serve.py'),'--host','127.0.0.1','--port',str(server_port)],cwd=ROOT,env=env,stdout=log,stderr=log)
            with httpx.Client(base_url=f'http://127.0.0.1:{server_port}',timeout=5,trust_env=False) as client:
                wait(client,'/health','POST')
            validator=subprocess.run([sys.executable,'-m','monsoon_r1.schema_validator',f'http://127.0.0.1:{server_port}'],cwd=ROOT,env=env,capture_output=True,text=True,timeout=120)
            (args.output/'official_validator.txt').write_text(validator.stdout+validator.stderr)
            if validator.returncode:
                raise RuntimeError('Official validator failed; inspect transcript')
            sys.path.insert(0,str(args.official_dir.resolve()))
            from monsoon_r1 import scoring
            from official_parity import check_parity
            parity=check_parity(scoring)
            (args.output/'official_helper_parity.json').write_text(json.dumps(parity,indent=2)+'\n')
            from monsoon_r1.repo_scan import scan
            scanned=scan(str(ROOT))
            (args.output/'official_repo_scan.json').write_text(json.dumps(scanned,indent=2)+'\n')
            if scanned['flags'] or scanned['points']!=15:
                raise RuntimeError('Official repository scan requires review')
            (args.output/'official_sources.json').write_text(json.dumps(source,indent=2)+'\n')
            print(json.dumps({'validator':'passed','scanner_points':scanned['points'],'flags':scanned['flags'],'official_commit':source['commit']}))
    finally:
        if server:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__=='__main__':
    main()
