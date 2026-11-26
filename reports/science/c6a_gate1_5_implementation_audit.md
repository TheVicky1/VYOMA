# C6-A Gate 1.5 independent implementation and inference-integration audit

**Decision: READY AFTER SPECIFIED FIXES.**  The isolated network implementation is
correct against the reviewed C6-A topology, but C6-A cannot safely be trained and
packaged for use until manifest-driven inference dispatch and its compatibility
tests exist.  Training is not authorized by this audit.

## Scope and repository state

Inspection occurred in `C:\Users\Vicky Patel\Desktop\1st Year\DevForge` at
`feat/vicky-science`, commit `666ccae2b202b20a65af20a99a56c509783b4609`.
`git worktree list --porcelain` shows that exact commit is also checked out at
`C:\Users\Vicky Patel\Desktop\1st Year\DevForge-h2` on
`feat/vicky-h2-qualification`; the shared commit is therefore not an isolation
boundary.  C6-A's implementation and its eight reported deliverables are
untracked files in the current worktree.  Numerous unrelated C1--C5 artifacts,
reports, and C6-A files are also untracked.  No reset, clean, stash, checkout,
commit, or push was performed.

Inspected implementation: `models/multiscale.py`, `models/transition.py`,
`tests/science/test_c6a_architecture.py`, `scripts/science/verify_c6a_architecture.py`,
`inference/engine.py`, `serve.py`, `tests/science/test_engine.py`, candidate
manifests, and all eight claimed C6-A deliverables.  The eight are present at
the paths named in `reports/science/c6a_implementation_diff.md`.

## Implementation finding: correct isolated architecture

`MultiScaleBranchResCNN` preserves the baseline input contract: 3 x 6 history
channels plus 2 static and 2 phase channels enter a 22-to-48 replicate-padded
3x3 stem; four blocks follow; the replicate-padded 48-to-6 head is added to
the last normalized history state.  Each `MultiScaleResidualBlock` implements
the reviewed order exactly:

1. 48-to-24 local 3x3 (dilation/padding 1) and 48-to-24 wide 3x3
   (dilation/padding 3), both with replicate padding;
2. channel concatenation to 48, `ChannelLayerNorm`, GELU;
3. 48-to-48 replicate-padded 3x3 fusion, `ChannelLayerNorm`, residual add,
   GELU.

The parameter result is exact, not approximate.  One split pair has
`2 * (48*24*9 + 24) = 20,784` parameters, identical to the replaced 48-to-48
convolution; the fusion convolution and both norms are unchanged.  The full
candidate and baseline each have 179,286 trainable parameters.  There are 14
candidate convolutions (stem + 4 x 3 block convolutions + head), consistent
with this design.

The reviewed theoretical receptive fields are also correct: local maximum
radius is `1 + 4*(1+1) + 1 = 10` (21x21); a path selecting every wide branch
has `1 + 4*(3+1) + 1 = 18` (37x37).  The random-init impulse test verifies
support through radius 18 and no support at radius 19.  That confirms graph
connectivity, not learned effective receptive field or forecasting skill.

## Tests: useful but incomplete for release integration

`..\\monsoon-gpu-venv\\Scripts\\python.exe -m pytest
tests/science/test_c6a_architecture.py -q` passed **11/11**.  The tests cover
shape/finite output, validation, parameter equality, impulse support,
nonzero finite branch gradients, deterministic eval output, all-convolution
replicate-padding configuration, strict incompatibility with a C3 state dict,
and a ten-step autoregressive loop.

Coverage gaps matter for training authorization: the constant-input padding
test does not prove no west/east wraparound; it does not probe the first three
rows/columns/corners where dilation-3 duplicate samples occur.  There is no
C6 manifest loading test, no legacy C3 engine regression test in the same
change, no unknown-architecture rejection test, and no C6 checkpoint/static/
transform tamper test through the public loader.

## Protected artifacts and sealed partition

Read-only SHA-256 checks matched exactly:

* C3-A `checkpoints/model.pt`: `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.
* C5-A `checkpoints/candidates/c5/c5a_retry/model.pt`:
  `35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9`.

No checkpoint was modified.  No training was run and no 2020--2021 data was
opened or evaluated.

## Untrained diagnostics

The reported high-frequency ratios are calculated in
`_gridding_and_boundary_diagnostics`: with generator seed 99, batch-two
standard-normal 33x33 inputs, and independently random-initialized models
(the caller sets `torch.manual_seed(0)` before constructing baseline then
candidate), it computes the predicted normalized residual `delta`; the ratio
is mean squared first differences in x plus y divided by mean squared delta.
It is 1.1985 for C3 and 2.1098 for C6.  Border/interior RMS uses a three-cell
border over that same delta and is 1.0117 vs 1.0212.

These are reproducible architecture smoke diagnostics, but not comparably
meaningful model-quality or gridding evidence: inputs are synthetic,
initializations differ, response scale differs (candidate RMS is about half
the baseline's), and the finite-difference numerator is not normalized by a
matched spectral distribution.  No claim that this is a gridding artifact is
supported.

Post-training, evaluate C3 and C6 on the identical 2018--2019 windows and
report per channel/lead (i) normalized spatial finite-difference energy and
radial power spectra of forecast error and forecast-minus-analysis residual,
(ii) the same measures separately for a 3-cell boundary band, interior, and
each corner, (iii) the dilation-3 lattice frequencies / checkerboard contrast,
and (iv) paired window-level differences with the predeclared moving-block
bootstrap.  Inspect maps only after these summaries; do not infer artifact
from a single scalar.

## Training-authorization conditions

1. Implement and test the manifest architecture dispatch specified in
   `c6a_inference_dispatch_proposal.md`; do not silently fall back to C3.
2. Add C6 edge/corner and no-periodic-wrap tests, including perturbations in
   the first/last three rows and columns.
3. Add public-loader compatibility, unknown-name, and artifact-tamper tests;
   prove existing C3 manifests/load/rollouts retain their behavior.
4. Create a C6 manifest only after a checkpoint exists, with explicit name,
   architecture hyperparameters, relative artifact paths, and verified hashes.
5. Re-run the agreed reproducible CPU benchmark after integration.  Keep the
   C3 default and official scoring/intervention definitions unchanged.

The underlying source and implementation were not changed by this audit.
