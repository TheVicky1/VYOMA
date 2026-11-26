"""Consolidate local acceptance; missing release gates never count as passes."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

from release_manifest import ROOT, SOURCE_DIRS, generate, strict_json, verify


def run_stage(name,command,output,timeout=300):
    """Bound execution and clean up this stage's process group, never other services."""
    started=time.monotonic()
    record={'name':name,'status':'failed','command':command}
    process=None
    with (output/f'{name}.log').open('w') as log:
        try:
            process=subprocess.Popen(command,cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',MONSOON_EVIDENCE_DIR=str(output)),stdout=log,stderr=subprocess.STDOUT,start_new_session=os.name=='posix')
            process.wait(timeout=timeout)
            record.update(status='passed' if process.returncode==0 else 'failed',exit_code=process.returncode)
        except subprocess.TimeoutExpired:
            record['reason']='Stage timeout'
        except OSError as exc:
            record['reason']=str(exc)
        finally:
            if process is not None:
                if os.name=='posix':
                    try:
                        os.killpg(process.pid,signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                elif process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                if os.name=='posix':
                    # A child might outlive an already-exited parent.
                    try:
                        os.killpg(process.pid,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
    record['wall_seconds']=round(time.monotonic()-started,3)
    record['log']=f'{name}.log'
    return record


def assess(stages,final=False):
    local=[s for s in stages if not s.get('external_gate')]
    local_ok=bool(local) and all(s['status']=='passed' for s in local)
    accepted=local_ok and all(s['status']=='passed' for s in stages)
    failed=any(s['status']=='failed' for s in stages)
    return {'local_acceptance_passed':local_ok,'final_release_accepted':accepted and final,'status':'failed' if failed else 'passed' if accepted and final else 'partial','exit_code':1 if failed else 2 if final and not accepted else 0}


def external_gates(path,manifest):
    names=('science_review','constrained_linux','submission_review')
    if not path:
        return [{'name':name,'status':'blocked','external_gate':True,'reason':'No reviewed final evidence supplied'} for name in names]
    evidence=strict_json(path)
    expected=hashlib.sha256(json.dumps(manifest['files'],sort_keys=True).encode()).hexdigest()
    if evidence.get('source_commit')!=manifest['source']['commit'] or evidence.get('model_hash')!=manifest['model_hash'] or evidence.get('inventory_sha256')!=expected:
        raise ValueError('External evidence does not match source/model/inventory')
    records=[]
    for name in names:
        item=evidence.get(name,{})
        # Deliberate human attestation, not inferred from a file existing.
        if item.get('approved') is not True or not isinstance(item.get('reviewer'),str) or not item['reviewer'].strip():
            records.append({'name':name,'status':'blocked','external_gate':True,'reason':'Missing explicit reviewer approval'})
            continue
        files=item.get('evidence_files',[])
        if not files:
            raise ValueError(f'{name} needs hash-verified evidence files')
        for record in files:
            candidate=(Path(path).resolve().parent/record['path']).resolve()
            if not candidate.is_relative_to(Path(path).resolve().parent):
                raise ValueError('External evidence path escapes evidence directory')
            if hashlib.sha256(candidate.read_bytes()).hexdigest()!=record['sha256']:
                raise ValueError(f'{name} evidence digest mismatch')
        if name=='science_review':
            from jsonschema import Draft202012Validator
            roles={r.get('role'):r for r in files}
            if not {'validation_report','shock_report'}.issubset(roles):
                raise ValueError('Science review needs matched validation and shock report files')
            for role in ('validation_report','shock_report'):
                report=strict_json(Path(path).resolve().parent/roles[role]['path'])
                Draft202012Validator(strict_json(ROOT/'contracts/schemas/scientific_report.json')).validate(report)
                counts=report['dataset_split_hashes']
                if report['checkpoint_hash']!=manifest['model_hash'] or counts['window_count_succeeded']<=0 or counts['window_count_total']!=counts['window_count_succeeded']+counts['window_count_failed']:
                    raise ValueError('Science review report identity/count mismatch')
                source=next((r for r in manifest['files'] if r['sha256']==roles[role]['sha256'] and r['path'] in manifest['reports']),None)
                if source is None:
                    raise ValueError('Science review report is not in the declared release inventory')
        if name=='constrained_linux':
            roles={r.get('role'):r for r in files}
            if 'linux_summary' not in roles or 'container_inspect' not in roles:
                raise ValueError('Linux review requires summary and docker inspect evidence')
            base=Path(path).resolve().parent
            linux=strict_json(base/roles['linux_summary']['path'])
            inspected=strict_json(base/roles['container_inspect']['path'])
            inspected=inspected[0] if isinstance(inspected,list) and len(inspected)==1 else inspected
            if not isinstance(inspected,dict):
                raise ValueError('Invalid docker inspect record')
            if linux.get('passed') is not True or linux.get('model_hash')!=manifest['model_hash'] or linux.get('source',{}).get('commit')!=manifest['source']['commit'] or linux.get('source',{}).get('dirty') is not False or linux.get('inventory_sha256')!=expected:
                raise ValueError('Linux run does not certify this clean release inventory')
            state=inspected.get('State',{})
            host=inspected.get('HostConfig',{})
            if state.get('OOMKilled') is not False or state.get('ExitCode')!=0 or host.get('NetworkMode')!='none' or host.get('ReadonlyRootfs') is not True:
                raise ValueError('Container exit/isolation evidence failed')
            if linux.get('repo_write_denied') is not True or linux.get('official_validator')!='pass' or linux.get('scanner_points')!=15:
                raise ValueError('Constrained Linux acceptance checks incomplete')
            quota,period=map(int,str(linux.get('cpu_quota','')).split())
            if period<=0 or abs(quota/period-4)>0.001 or not 0<int(linux.get('memory_limit',0))<=6*1024**3 or not 0<linux.get('readiness_s',999)<=120:
                raise ValueError('Linux CPU/memory/readiness constraints unverified')
            requests=linux.get('requests',[])
            if not {1,10,14}.issubset({r.get('steps') for r in requests}) or any(not 0<r.get('wall_s',999)<5 or not 0<r.get('bytes',0)<80*1024**2 for r in requests):
                raise ValueError('Linux request horizon/latency/size evidence incomplete')
            official=strict_json(Path(__file__).with_name('official_sources.json'))
            if linux.get('official_source_manifest')!=official:
                raise ValueError('Linux official tooling identity mismatch')
            timing=linux.get('ten_step_timing',{})
            if timing.get('samples',0)<10 or not 0<timing.get('max_s',999)<5 or not 0<float(linux.get('memory_peak_bytes',0))<6_000_000_000:
                raise ValueError('Linux timing or memory evidence incomplete')
        if name=='submission_review':
            roles={r.get('role'):r for r in files}
            if 'brief_pdf' not in roles or item.get('repository_public_verified') is not True or item.get('deadline_verified') is not True or item.get('license_inventory_reviewed') is not True or item.get('ci_verified') is not True:
                raise ValueError('Submission review needs the final PDF, public-repository and deadline verification')
            try:
                from pypdf import PdfReader
            except ImportError:
                records.append({'name':name,'status':'blocked','external_gate':True,'reason':'Install release-tools dependencies to validate final PDF'})
                continue
            reader=PdfReader(Path(path).resolve().parent/roles['brief_pdf']['path'])
            if not 1<=len(reader.pages)<=2 or any('DRAFT' in (page.extract_text() or '') for page in reader.pages):
                raise ValueError('Final brief must be at most two pages and not a draft')
        records.append({'name':name,'status':'passed','external_gate':True,'reviewer':item['reviewer'],'evidence_files':files,'scope':'Explicit human review attestation; not automatic scientific qualification'})
    return records


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--official-dir',type=Path)
    parser.add_argument('--final',action='store_true')
    parser.add_argument('--reviewed-evidence',type=Path)
    args=parser.parse_args()
    output=args.output.resolve()
    if args.final and output.is_relative_to(ROOT):
        parser.error('Final evidence output must be outside the checkout')
    if output.exists() and any(output.iterdir()):
        parser.error('Use a new empty evidence directory; previous evidence is never overwritten')
    output.mkdir(parents=True,exist_ok=True)
    stages=[]
    manifest=None
    started=datetime.now(timezone.utc).isoformat()
    try:
        manifest=generate(final=args.final)
        (output/'release_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        stages.append({'name':'release_inventory','status':'passed'})
        commands=[
            ('dependencies',[sys.executable,'-m','pip','check']),
            ('environment',[sys.executable,str(ROOT/'scripts/platform/dependency_snapshot.py'),'capture','--output',str(output/'environment.json')]),
            ('lint',[sys.executable,'-m','ruff','check','serve.py',*[directory for directory in SOURCE_DIRS if (ROOT/directory).is_dir()]]),
            ('tests',[sys.executable,'-m','pytest','-q','--junitxml',str(output/'tests.xml')]),
            ('genuine_engine',[sys.executable,str(ROOT/'scripts/platform/smoke_real_engine.py')]),
            ('official_http',[sys.executable,str(ROOT/'scripts/platform/check_h1_http.py')]),
            ('product_http',[sys.executable,str(ROOT/'scripts/platform/check_product_http.py')]),
            ('fresh_export',[sys.executable,str(ROOT/'scripts/platform/check_exported_bundle.py')]),
        ]
        for name,command in commands:
            stage=run_stage(name,command,output)
            if name=='tests' and (output/'tests.xml').exists():
                suites=list(ET.parse(output/'tests.xml').getroot().iter('testsuite'))
                stage['counts']={key:sum(int(s.get(key,0)) for s in suites) for key in ('tests','failures','errors','skipped')}
                stage['note']='Skipped tests are recorded, not evidence of a passed scientific gate'
            stages.append(stage)
            print(f"{name}: {stage['status']}",flush=True)
        if args.official_dir:
            stages.append(run_stage('official_tooling',[sys.executable,str(ROOT/'scripts/platform/check_official.py'),'--official-dir',str(args.official_dir.resolve()),'--output',str(output/'official')],output))
        else:
            stages.append({'name':'official_tooling','status':'blocked','reason':'Provide --official-dir containing pinned tooling'})
        if os.environ.get('PLAYWRIGHT_MODULE'):
            stages.append(run_stage('browser',[sys.executable,str(ROOT/'scripts/platform/check_browser.py')],output))
        else:
            stages.append({'name':'browser','status':'blocked','reason':'Set PLAYWRIGHT_MODULE and provide Node/browser prerequisites'})
        verify(manifest,final=args.final)
        stages.append({'name':'inventory_unchanged','status':'passed'})
        stages.extend(external_gates(args.reviewed_evidence,manifest))
    except (Exception,KeyboardInterrupt) as exc:
        stages.append({'name':'acceptance_integrity','status':'failed','reason':str(exc) or type(exc).__name__})
    outcome=assess(stages,args.final)
    result={'schema_version':'1.0.0','started_utc':started,'finished_utc':datetime.now(timezone.utc).isoformat(),'mode':'final' if args.final else 'development','source':manifest['source'] if manifest else None,'model_hash':manifest['model_hash'] if manifest else None,'stages':stages,**outcome}
    (output/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Release acceptance',f"Status: {outcome['status']}",f"Local acceptance passed: {outcome['local_acceptance_passed']}",f"Final release accepted: {outcome['final_release_accepted']}",'']
    lines.extend(f"- {s['name']}: {s['status']} {s.get('reason','')}" for s in stages)
    (output/'SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(outcome),flush=True)
    return outcome['exit_code']


if __name__=='__main__':
    sys.exit(main())
