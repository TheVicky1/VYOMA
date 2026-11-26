# C6-A inference dispatch proposal

## Current finding

`inference/engine.py:164-171` reads `manifest["architecture"]` but always
instantiates `MonsoonResCNN`.  `serve.py` correctly delegates genuine loads to
`load_engine`, so the smallest safe change is confined to the engine's model
factory and tests.  Hash verification already happens before checkpoint load
for checkpoint, static fields, and transforms; retain that ordering.

## Minimal safe design

Add a private factory, for example `_build_model_from_manifest(arch)`, and
call it only after the existing manifest, channel, static, transform-version,
and SHA-256 checks succeed.

* Require `architecture` to be a mapping and `architecture.name` to be a
  string.
* For exactly `MonsoonResCNN`, construct the existing class with the existing
  five dimensions.  This preserves every current C3/C5 manifest and default.
* For exactly `MultiScaleBranchResCNN`, import the isolated class and require
  `in_history_days`, `dynamic_channels`, `static_channels`, `hidden_channels`,
  `num_blocks`, `local_dilation`, and `large_dilation`.  Pass every value
  explicitly.  Gate C6-A initially to the reviewed values 3, 6, 2, 48, 4, 1,
  3 (or explicitly validate the compatible even-hidden/positive-dilation
  domain if variants are intended).
* Any absent, malformed, or unrecognized name must raise `ArtifactLoadError`
  before `torch.load`; there must be no default or fallback class.
* Strictly load the verified checkpoint with `model.load_state_dict(...,
  strict=True)` and wrap failure as `ArtifactLoadError`, as today.

The future C6 manifest must name `MultiScaleBranchResCNN`, include both
dilation fields, use an artifact-local/relative checkpoint path, and include
the checkpoint, static, and transforms SHA-256 values.  It must not overwrite
the C3 manifest or default artifact directory.

## Compatibility tests required

1. Load an unchanged C3-A manifest and assert type `MonsoonResCNN`, exact
   metadata, deterministic one- and ten-step output, and no change to the
   default serving path.
2. Build a temporary C6 artifact fixture with a valid random C6 state dict,
   static/transforms copies and correct hashes; assert public `load_engine`
   returns `MultiScaleBranchResCNN` and completes deterministic rollouts.
3. Assert an unknown architecture, missing name, missing dilation field, and
   incompatible channel/dimension each fail with `ArtifactLoadError` before
   model state loading.
4. For both architectures independently, alter one byte of checkpoint,
   static, and transforms and assert SHA-256 rejection.
5. Assert a C3 state dict cannot load as C6 and a C6 state dict cannot load
   as C3, including through the public factory.
6. Exercise `serve.py` genuine mode with C3 after the factory change; it must
   remain CPU-only and preserve normal product/API contracts.

No loader code is implemented by this proposal.
