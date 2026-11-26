import json
from pathlib import Path

from product_api.scientific_context import training_context


def test_training_context_flags_legacy_note_without_rewriting_report():
    root=Path(__file__).resolve().parents[2]
    report=json.loads((root/'reports/science/c3a_val_benchmark.json').read_text())
    before=json.dumps(report,sort_keys=True)
    result=training_context(root,report['checkpoint_hash'],report)
    assert result['training_evidence']['logged_max_horizon']==10
    assert result['source_note_warnings']
    assert json.dumps(report,sort_keys=True)==before


def test_wrong_checkpoint_and_invalid_log_cannot_supply_training_evidence(tmp_path):
    directory=tmp_path/'reports/science'
    directory.mkdir(parents=True)
    (directory/'bad_training_log.json').write_text('invalid JSON')
    (directory/'other_training_log.json').write_text(json.dumps({'checkpoint_sha256':'wrong','history':[{'horizon':14}]}))
    result=training_context(tmp_path,'a'*64,{'limitations':[]})
    assert result['training_evidence'] is None
    assert result['source_note_warnings']==[]
