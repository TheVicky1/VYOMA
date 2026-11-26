# Judge submission compliance audit

**Audit scope:** read-only inspection of the repository at `feat/vicky-science`.
No server, training, validator, or sealed-test evaluation was run.  This report
does not assess incomplete C6-A training artifacts as a production candidate.

| Mandatory requirement | Status | Evidence |
| --- | --- | --- |
| Root genuine serving entry point | **PASS** | Root `serve.py` exists.  Default startup calls `load_inference_engine("artifacts", dev_mock=False)`, which calls `inference.engine.load_engine(..., device="cpu")`.  The normal path does not use the development mock. |
| Committed ordinary-Git offline weights and artifacts | **PASS** | `checkpoints/model.pt`, `artifacts/manifest.json`, `artifacts/static.npz`, and `artifacts/transforms.json` are tracked.  `checkpoints/model.pt` is a 726,425-byte PyTorch ZIP checkpoint (`PK` bytes), not a Git LFS pointer; its Git object size is also 726,425 bytes. |
| Official schema-validator rehearsal | **PENDING FINAL REHEARSAL** | Required invocation is `python -m monsoon_r1.schema_validator http://localhost:8000`.  The `monsoon_r1` module is absent from both `..\\monsoon-gpu-venv` and `..\\monsoon-venv`; no official kit location was found in the inspected workspace.  A genuine C3-A model is available, but the server and official validator have not been run together. |
| Two-page PDF brief | **FAIL** | No PDF file exists anywhere in the repository; therefore no two-page, evidence-supported brief is available. |

## 1. Serving execution path

The command `python serve.py` resolves to the root entry point.  It creates a
FastAPI/uvicorn server on `0.0.0.0:8000` by default.  Unless the user
explicitly supplies `--dev-mock` or sets `MONSOON_DEV_MOCK`, it loads the real
engine.  The real engine reads `artifacts/manifest.json`, verifies SHA-256 for
the checkpoint/static/transforms before model deserialization, constructs
`MonsoonResCNN` from the manifest, loads the state dict, and performs a CPU
warmup.  Startup exits nonzero on real-engine failure; there is no silent
prediction fallback.  `DevMockClimateEngine` is explicitly opt-in and should
not be used for a judge submission.

The active production manifest identifies `MonsoonResCNN-1.0.0` and points to
`../checkpoints/model.pt`.  Its expected and observed checkpoint SHA-256 is
`502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.

## 2. Offline inference closure

Runtime chain:

`serve.py` -> `inference.engine` -> `inference.rollout` / `inference.transforms`
-> `models.transition` -> local `checkpoints/model.pt`,
`artifacts/static.npz`, and `artifacts/transforms.json`.

Serving/runtime packages are Python, FastAPI, Uvicorn, NumPy, PyYAML, and
PyTorch (the latter is listed in `requirements/engine.txt`).  `httpx` appears
in platform/development dependencies but is not imported by the root serving
chain.  Static source inspection found no requests, HTTP client, model
download, external API credential, cloud-storage, or network initialization
in this closure.  Package installation is a deployment-time concern; runtime
does not download weights.

## 3. Git integrity and size

Tracked production files are ordinary Git entries, including root model/artifact
files and candidate artifact manifests.  No `.gitattributes` LFS mapping was
reported for the inspected root checkpoint/artifact files, and its initial
bytes are a real PyTorch archive rather than `version https://git-lfs...`.

The production checkpoint is approximately **0.69 MiB**, far below common Git
hosting single-file limits (for example GitHub's 100 MiB warning/blocking
threshold).  The root static artifact is 7,999 bytes and transforms artifact
is 686 bytes.  No runtime download is required.

## 4. Final rehearsal requirements

Install or activate the official kit environment containing `monsoon_r1`, then
start the genuine default server from repository root (do not pass
`--dev-mock`) and run exactly:

```powershell
python -m monsoon_r1.schema_validator http://localhost:8000
```

Record the validator version, command exit code, server logs, and loaded
manifest/checkpoint SHA-256.  This remains a final rehearsal rather than a
C6-A prerequisite: C6-A has no completed trained checkpoint or manifest.

## Submission gaps

1. Obtain the official validator kit/environment and run the genuine-model
   rehearsal.
2. Add an exactly two-page PDF brief inside the repository, limited to
   evidence supported by the existing C3-A validation reports unless and until
   C6-A completes training and qualification.
