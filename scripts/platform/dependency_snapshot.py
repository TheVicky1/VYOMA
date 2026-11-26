"""Capture/verify exact installed packages with explicit platform scope."""
import argparse
import json
import importlib.metadata
import tomllib
from pathlib import Path
import sys

from release_manifest import environment


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['capture','verify'])
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--scope',choices=['all','runtime'],default='all')
    args=parser.parse_args()
    current=environment()
    # The local project is installed separately from pinned external packages.
    current['packages'].pop('monsoon-twin',None)
    current['scope']=args.scope
    if args.scope=='runtime':
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name
        root=Path(__file__).resolve().parents[2]
        seeds=tomllib.loads((root/'pyproject.toml').read_text())['project']['dependencies']+['uvicorn[standard]']
        pending=[Requirement(seed) for seed in seeds]
        seen=set()
        included=set()
        while pending:
            requirement=pending.pop()
            key=(canonicalize_name(requirement.name),tuple(sorted(requirement.extras)))
            if key in seen:
                continue
            seen.add(key)
            distribution=importlib.metadata.distribution(requirement.name)
            if distribution.version not in requirement.specifier:
                raise ValueError(f'Installed runtime dependency does not satisfy {requirement}')
            included.add(canonicalize_name(distribution.metadata['Name']))
            for text in distribution.requires or []:
                child=Requirement(text)
                if child.marker is None or any(child.marker.evaluate({'extra':extra}) for extra in ('',*requirement.extras)):
                    pending.append(child)
        current['packages']={name:version for name,version in current['packages'].items() if canonicalize_name(name) in included}
    if args.action=='verify':
        expected=json.loads(args.output.read_text())
        if current!=expected:
            raise SystemExit('Environment differs from platform-scoped dependency snapshot')
    else:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(current,indent=2)+'\n')
        args.output.with_suffix('.constraints.txt').write_text('# Exact installed versions; valid only for platform/Python in adjacent JSON.\n'+'\n'.join(f'{name}=={version}' for name,version in current['packages'].items())+'\n')
    print(json.dumps({'verified':True,'python':sys.version.split()[0],'system':current['system'],'packages':len(current['packages'])}))


if __name__=='__main__':
    main()
