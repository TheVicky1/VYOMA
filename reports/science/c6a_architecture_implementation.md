# C6-A Architecture Implementation — `MultiScaleBranchResCNN`

## 1. Summary & Isolation Scope
- **Module:** `models/multiscale.py`
- **Classes:** `MultiScaleResidualBlock`, `MultiScaleBranchResCNN`
- **Isolation:** Implemented in a standalone module without modifying `models/transition.py` (`MonsoonResCNN`), `models/__init__.py`, `inference/engine.py`, `serve.py`, C3-A (`checkpoints/model.pt`), or C5-A (`checkpoints/candidates/c5/c5a_retry/model.pt`).
- **Training Status:** **Untrained** (architecture implementation and technical verification only; no training was run).

## 2. Architectural Specification
`MultiScaleBranchResCNN` preserves the exact input/output contract and residual prediction formulation of `MonsoonResCNN`:
- **Inputs:** `history_norm` `[B, 3, 6, H, W]`, `static_norm` `[B, 2, H, W]`, `phase_sincos` `[B, 2]`
- **Output:** `history_norm[:, -1] + delta_norm` `[B, 6, H, W]`
- **Stem:** `Conv2d(22 -> 48, k=3, padding=1, replicate)` -> `ChannelLayerNorm(48)` -> `GELU`
- **Residual Backbone (`num_blocks=4`):** Each `MultiScaleResidualBlock` splits the first `48 -> 48` 3x3 convolution into two parallel branches concatenated along channels (`dim=1`):
  - Local branch: `Conv2d(48 -> 24, k=3, dilation=1, padding=1, replicate)`
  - Large-scale branch: `Conv2d(48 -> 24, k=3, dilation=3, padding=3, replicate)`
  - Fusion: `ChannelLayerNorm(48)` -> `GELU` -> `Conv2d(48 -> 48, k=3, dilation=1, padding=1, replicate)` -> `ChannelLayerNorm(48)` -> residual addition (`x + h`) -> `GELU`
- **Head:** `Conv2d(48 -> 6, k=3, padding=1, replicate)`

## 3. Parameter Parity & Receptive Field
| Metric | Baseline (`MonsoonResCNN`) | C6-A (`MultiScaleBranchResCNN`) | Delta |
|---|---:|---:|---:|
| Trainable parameters | 179,286 | 179,286 | 0 (+0.0%) |
| `Conv2d` layers | 10 | 14 | +4 |
| Theoretical RF (large path) | 21x21 (radius 10) | 37x37 (radius 18) | +16 cells (+8 radius) |
| Theoretical RF (local path) | 21x21 (radius 10) | 21x21 (radius 10) | 0 |
| Empirical untrained RF (`45x45`) | 21x21 (radius 10) | 37x37 (radius 18) | +16 cells (+8 radius) |

## 4. Checkpoint Compatibility
- Strict `load_state_dict` from C3-A (`checkpoints/model.pt`) fails with `RuntimeError` as expected because `ResidualBlock.conv1` is replaced by `MultiScaleResidualBlock.branch_local` and `MultiScaleResidualBlock.branch_large`.
- C6-A requires training from scratch in an isolated candidate directory when training is explicitly authorized.

