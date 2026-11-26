"""Keep acceptance outputs outside a final read-only checkout when requested."""
import os
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def evidence_path(name):
    if Path(name).name!=name:
        raise ValueError('Evidence name must be a filename')
    output=Path(os.environ.get('MONSOON_EVIDENCE_DIR',str(ROOT/'reports/platform')))
    output.mkdir(parents=True,exist_ok=True)
    return output/name
