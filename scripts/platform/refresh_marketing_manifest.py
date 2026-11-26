"""Refresh/check the static marketing inventory without changing its assets."""
import argparse
import json
from pathlib import Path

from release_manifest import ROOT,file_record


def build_manifest(directory):
    root=Path(directory).resolve()
    manifest_path=root/'marketing-manifest.json'
    previous=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    excluded=previous.get('excludedSourceFiles',[])
    files=[]
    for path in sorted(root.rglob('*')):
        if any(part in ('node_modules','__pycache__','.git') for part in path.relative_to(root).parts):
            continue
        if path==manifest_path or not path.is_file():
            continue
        relative=path.relative_to(root).as_posix()
        if relative in excluded or relative.endswith(('.pyc','.DS_Store')):
            continue
        files.append(file_record(root,relative))
    return {'generatedBy':'scripts/platform/refresh_marketing_manifest.py','scope':'Independent static marketing inventory; not climate model release acceptance','pages':sorted(p.name for p in root.glob('*.html')),'modules':sorted(p.name for p in root.glob('*.js')),'urlAliasesRequired':previous.get('urlAliasesRequired',[]),'bareModuleSpecifiers':previous.get('bareModuleSpecifiers',[]),'excludedSourceFiles':excluded,'fileCount':len(files),'files':files}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    root=ROOT/'vyoma-frontend/marketing'
    current=build_manifest(root)
    target=root/'marketing-manifest.json'
    if args.check:
        if json.loads(target.read_text())!=current:
            raise SystemExit('Marketing inventory is stale; regenerate it explicitly')
    else:
        target.write_text(json.dumps(current,indent=2)+'\n')
    print(json.dumps({'verified':True,'files':current['fileCount'],'pages':current['pages']}))


if __name__=='__main__':
    main()
