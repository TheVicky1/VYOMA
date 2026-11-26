"""Linux genuine-server rehearsal. Run with read-only repo and network none."""
import json
import hashlib
import statistics
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

OUT = Path('/tmp/rehearsal')
OUT.mkdir(parents=True, exist_ok=True)


def main():
    result = {
        'platform': platform.platform(),
        'machine': platform.machine(),
        'python_version': platform.python_version(),
        'passed': False,
        'failure_stage': None,
        'scope': 'Linux runtime and contract rehearsal; not forecast qualification',
    }
    env = dict(os.environ, PYTHONPATH='/sub:/opt/official')
    server = None
    stage = 'preflight'
    try:
        sys.path.insert(0, '/sub')
        sys.path.insert(0, '/sub/scripts/platform')
        from release_manifest import generate, verify
        from check_official import verify_sources
        verify_sources('/opt/official')
        from dependency_snapshot import environment
        manifest=generate()
        (OUT/'release_manifest.json').write_text(json.dumps(manifest,indent=2))
        result.update(source=manifest['source'],model_hash=manifest['model_hash'],inventory_sha256=hashlib.sha256(json.dumps(manifest['files'],sort_keys=True).encode()).hexdigest())
        snapshot=environment()
        snapshot['packages'].pop('monsoon-twin',None)
        snapshot['scope']='all'
        (OUT/'environment.json').write_text(json.dumps(snapshot,indent=2))
        (OUT/'linux.constraints.txt').write_text('\n'.join(f'{name}=={version}' for name,version in snapshot['packages'].items())+'\n')
        # Installed versions are platform-scoped evidence, not a universal lock.
        for label, command in [
            ('pip_check', [sys.executable, '-m', 'pip', 'check']),
            ('packages', [sys.executable, '-m', 'pip', 'freeze']),
        ]:
            cp = subprocess.run(command, env=env, capture_output=True, text=True, timeout=60)
            (OUT / f'{label}.txt').write_text(cp.stdout + cp.stderr)
            if cp.returncode:
                raise RuntimeError(f'{label} failed')
        # Verify non-root UID, writable /tmp, read-only rootfs, read-only /sub, and blocked external network.
        uid = os.getuid()
        result['uid'] = uid
        if uid != 10001:
            raise RuntimeError(f'Expected non-root UID 10001, got {uid}')
        result['non_root_execution'] = 'PASS'

        tmp_probe = OUT / '.tmp-write-probe'
        tmp_probe.write_text('ok')
        tmp_probe.unlink()
        result['tmp_writable'] = 'PASS'

        try:
            with open('/opt/.rootfs-write-probe', 'w') as f:
                f.write('unexpected')
        except OSError:
            result['rootfs_read_only'] = 'PASS'
        else:
            os.unlink('/opt/.rootfs-write-probe')
            raise RuntimeError('Root filesystem is writable; expected --read-only')

        try:
            with open('/sub/.rehearsal-write-probe', 'w') as f:
                f.write('unexpected writable mount')
        except OSError:
            result['repo_write_denied'] = True
        else:
            os.unlink('/sub/.rehearsal-write-probe')
            raise RuntimeError('Repository is writable; use the documented read-only mount')

        import socket
        try:
            sock = socket.create_connection(('1.1.1.1', 80), timeout=1.0)
            sock.close()
        except OSError:
            result['external_network_blocked'] = 'PASS'
        else:
            raise RuntimeError('External network access succeeded; expected --network none')
        result['cpu_quota'] = read_cgroup('cpu.max')
        if result['cpu_quota']=='unavailable':
            result['cpu_quota']=read_cgroup('cpu/cpu.cfs_quota_us')+' '+read_cgroup('cpu/cpu.cfs_period_us')
        result['memory_limit'] = read_cgroup('memory.max', 'memory/memory.limit_in_bytes')
        result['official_source_manifest'] = json.loads(Path('/opt/official/source_manifest.json').read_text())
        quota,period=map(int,result['cpu_quota'].split())
        if abs(quota/period-4)>0.001 or not 0<int(result['memory_limit'])<=6*1024**3:
            raise RuntimeError('CPU/memory constraints do not match rehearsal policy')
        with open(OUT / 'server.log', 'w') as log:
            stage = 'startup'
            start = time.perf_counter()
            server = subprocess.Popen([sys.executable, '/sub/serve.py', '--port', '8000'], env=env, stdout=log, stderr=subprocess.STDOUT)
            from monsoon_r1.client import wait_ready
            ok, reason = wait_ready('http://127.0.0.1:8000', 120, allow_private=True, abort=lambda: server.poll() is not None)
            result['readiness_s'] = time.perf_counter() - start
            if not ok:
                raise RuntimeError(f'Not ready: {reason}')
            stage = 'official_validator'
            cp = subprocess.run([sys.executable, '-m', 'monsoon_r1.schema_validator', 'http://127.0.0.1:8000'], env=env, capture_output=True, text=True, timeout=90)
            (OUT / 'official_validator.txt').write_text(cp.stdout + cp.stderr)
            if cp.returncode:
                raise RuntimeError('Official validator failed')
            result['official_validator'] = 'pass'
            # Run the scanner on the exact mounted tree, not just the image.
            stage = 'official_scanner'
            from monsoon_r1.repo_scan import scan
            scanned = scan('/sub')
            (OUT / 'official_repo_scan.json').write_text(json.dumps(scanned, indent=2))
            result['scanner_points'] = scanned['points']
            if scanned['flags'] or scanned['points']!=15:
                raise RuntimeError('Repository scanner flags require review')
            # Actual observed input, explicit horizons and repeat equality.
            stage = 'forecast_response'
            import requests
            fixture = json.loads(Path('/sub/demo_inputs/sample_initial_state.json').read_text())
            session = requests.Session()
            session.trust_env = False
            timings = []
            previous = None
            for steps in (1, 10, 14, *([10]*10)):
                payload = {k: fixture[k] for k in ('init_states', 'doy_sincos')}
                payload.update(steps=steps, perturbation=None)
                t0 = time.perf_counter()
                response = session.post('http://127.0.0.1:8000/simulate', json=payload, timeout=5, allow_redirects=False)
                response.raise_for_status()
                output = response.json()['rollout']
                from contracts.engine import validate_rollout
                import numpy as np
                validate_rollout(np.asarray(output),steps)
                elapsed = time.perf_counter() - t0
                if elapsed >= 5 or len(output) != steps or len(response.content)>=80*1024**2:
                    raise RuntimeError('Response deadline or horizon failed')
                if steps == 10:
                    if previous is not None and previous != output:
                        raise RuntimeError('Repeated genuine rollout differs')
                    previous = output
                timings.append({'steps':steps, 'wall_s':elapsed, 'bytes':len(response.content)})
            result['requests'] = timings
            raw_peak = read_cgroup('memory.peak', 'memory/memory.max_usage_in_bytes')
            result['memory_peak_bytes'] = raw_peak
            if raw_peak == 'unavailable':
                stage = 'memory_telemetry_unavailable'
                raise RuntimeError('Memory peak cgroup telemetry unavailable')
            try:
                peak_int = int(raw_peak)
            except ValueError as exc:
                stage = 'memory_telemetry_unavailable'
                raise RuntimeError(f'Non-integer memory peak telemetry: {raw_peak!r}') from exc
            if peak_int <= 0:
                stage = 'memory_telemetry_unavailable'
                raise RuntimeError(f'Invalid non-positive memory peak telemetry: {peak_int}')
            if peak_int >= 6_000_000_000:
                stage = 'memory_limit_exceeded'
                raise RuntimeError(f'Memory peak {peak_int} bytes exceeds conservative 6 GB margin')
            durations=[r['wall_s'] for r in timings if r['steps']==10]
            result['ten_step_timing']={'samples':len(durations),'p50_s':statistics.median(durations),'p95_s':float(np.percentile(durations,95)),'max_s':max(durations),'scope':'Full client-observed HTTP request including decode/validation; not engine-only time'}
            stage = 'manifest_verify'
            verify(manifest)
            result['passed'] = True
    except Exception as exc:
        result['failure_stage'] = stage
        result['error'] = str(exc)
        (OUT / 'error.txt').write_text(traceback.format_exc())
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        (OUT / 'summary.json').write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


def read_cgroup(*names):
    for name in names:
        p = Path('/sys/fs/cgroup') / name
        if p.exists():
            return p.read_text().strip()
    return 'unavailable'


if __name__ == '__main__':
    sys.exit(main())
