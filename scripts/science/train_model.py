"""CLI entrypoint to train MonsoonResCNN and export H1 artifacts."""

from __future__ import annotations

from pathlib import Path
import sys
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.train import train_and_export  # noqa: E402


def main() -> int:
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    model_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "model.yaml").read_text(encoding="utf-8"))
    train_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "training.yaml").read_text(encoding="utf-8"))

    summary = train_and_export(REPO_ROOT, data_cfg, model_cfg, train_cfg)
    print(f"Training complete. Best val_loss={summary['best_val_loss']}, ckpt_sha256={summary['checkpoint_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

