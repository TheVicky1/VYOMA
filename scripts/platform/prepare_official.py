"""Explicit build-time download of pinned, digest-checked official tooling."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    source=json.loads(Path(__file__).with_name('official_sources.json').read_text())
    destination=args.output/'monsoon_r1'
    destination.mkdir(parents=True,exist_ok=True)
    for name,expected in source['sha256'].items():
        url=f"https://raw.githubusercontent.com/OfficialAbhinavSingh/yug-monsoon-kit/{source['commit']}/monsoon_r1/{name}"
        with urllib.request.urlopen(url,timeout=30) as response:
            data=response.read(2*1024*1024)
        if hashlib.sha256(data).hexdigest()!=expected:
            raise ValueError(f'Official source digest mismatch: {name}')
        temporary=destination/(name+'.tmp')
        temporary.write_bytes(data)
        temporary.replace(destination/name)
    (args.output/'source_manifest.json').write_text(json.dumps(source,indent=2)+'\n')
    print('Pinned official tooling downloaded and verified; no submission code modified')


if __name__=='__main__':
    main()
