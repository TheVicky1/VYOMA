"""Bounded, checkpoint-matched context for recorded scientific reports.

Training logs are recorded evidence, not a fresh training/accuracy measurement.
Original producer reports are preserved, including inconsistent legacy notes.
"""
import json
import math


def training_context(root,model_hash,report):
    def invalid(value):
        raise ValueError('Nonfinite training record')
    evidence=None
    for path in sorted((root/'reports/science').glob('*training_log.json')):
        try:
            if path.is_symlink() or path.stat().st_size>8*1024**2:
                continue
            data=json.loads(path.read_text(),parse_constant=invalid)
            if not isinstance(data,dict) or data.get('checkpoint_sha256')!=model_hash:
                continue
            records=[item for item in data.get('history',[]) if isinstance(item,dict) and type(item.get('horizon')) is int and item['horizon']>0]
            if not records:
                continue
            maximum=max(item['horizon'] for item in records)
            last=next(item for item in reversed(records) if item['horizon']==maximum)
            evidence={'source':path.name,'checkpoint_hash':model_hash,'logged_max_horizon':maximum,'scope':'Recorded matching training run; not independent accuracy evidence or proof of no overfitting'}
            if all(type(last.get(k)) in (int,float) and math.isfinite(last[k]) for k in ('train_loss','val_loss')):
                train,val=last['train_loss'],last['val_loss']
                evidence['last_logged_losses']={'horizon':maximum,'train_loss':train,'validation_loss':val,'relative_gap_percent':100*(val-train)/train if train>0 and math.isfinite(100*(val-train)/train) else None,'scope':'Last logged epoch at this horizon; losses are not physical-unit RMSE'}
            break
        except (OSError,ValueError,TypeError):
            continue
    warnings=[]
    if evidence and evidence['logged_max_horizon']>4 and any('H1 checkpoint' in str(note) and 'horizon=4' in str(note) for note in report.get('limitations',[])):
        warnings.append(f"Producer report contains a legacy H1 horizon=4 note; matching training log {evidence['source']} records horizon {evidence['logged_max_horizon']}. Original report is preserved unchanged.")
    return {'training_evidence':evidence,'source_note_warnings':warnings}
