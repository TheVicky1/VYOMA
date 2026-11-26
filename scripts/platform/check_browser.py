"""Launch genuine services and run the Chrome/Playwright application acceptance suite.

Requires a Node runtime and Playwright installation. Set PLAYWRIGHT_MODULE to the
module path and optionally BROWSER_EXECUTABLE to a locally installed browser.
No browser installation or network access is performed by this runner.
"""
import os

from evidence import evidence_path
import shutil
import subprocess
import sys
import tempfile

import httpx

from check_product_http import ROOT, port, wait


def main():
    node=shutil.which('node')
    if not node or not os.environ.get('PLAYWRIGHT_MODULE'):
        raise SystemExit('Provide node on PATH and PLAYWRIGHT_MODULE before running')
    processes=[]
    engine_port,product_port=port(),port()
    env=dict(os.environ,PYTHONPATH=str(ROOT),PYTHONDONTWRITEBYTECODE='1')
    with tempfile.TemporaryFile() as log:
        try:
            processes.append(subprocess.Popen([sys.executable,str(ROOT/'serve.py'),'--host','127.0.0.1','--port',str(engine_port)],cwd=ROOT,env=env,stdout=log,stderr=log))
            with httpx.Client(base_url=f'http://127.0.0.1:{engine_port}',timeout=10,trust_env=False) as client:
                wait(client,'/health','POST')
            processes.append(subprocess.Popen([sys.executable,'-m','dashboard.serve_dashboard','--port',str(product_port),'--simulation-url',f'http://127.0.0.1:{engine_port}'],cwd=ROOT,env=env,stdout=log,stderr=log))
            with httpx.Client(base_url=f'http://127.0.0.1:{product_port}',timeout=10,trust_env=False) as client:
                wait(client,'/api/metadata')
            screenshot=evidence_path('dashboard-observatory.png')
            env.update(BROWSER_URL=f'http://127.0.0.1:{product_port}',BROWSER_SCREENSHOT=str(screenshot),BROWSER_EXPLORER_SCREENSHOT=str(evidence_path('dashboard-explorer.png')),BROWSER_ENGINE_PID=str(processes[0].pid),BROWSER_ENGINE_PORT=str(engine_port),BROWSER_PYTHON=sys.executable)
            result=subprocess.run([node,str(ROOT/'tests/e2e/audit_repairs.cjs')],cwd=ROOT,env=env,capture_output=True,text=True,timeout=180)
            (evidence_path('browser_repair_test.txt')).write_text(result.stdout+result.stderr)
            print(result.stdout+result.stderr)
            print(f'Screenshot: {screenshot}')
            if result.returncode:
                raise RuntimeError('Browser acceptance failed; inspect transcript')
        except Exception:
            log.seek(0)
            print(log.read().decode()[-5000:])
            raise
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__=='__main__':
    main()
