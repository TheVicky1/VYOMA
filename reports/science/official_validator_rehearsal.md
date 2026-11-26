# Official schema-validator rehearsal

## Official kit and environment

* Repository: `OfficialAbhinavSingh/yug-monsoon-kit`
* Exact detached commit: `689c8798bbff7f318a1e74878a6985abc646080a`
* Installed official package: `monsoon-r1-kit 1.0.0`
* Validator environment:
  `C:\Users\Vicky Patel\Desktop\1st Year\monsoon-validator-venv`
* Validator module: `monsoon_r1.schema_validator`

The validator environment was kept separate from the GPU training
environment.  The genuine server used the existing GPU environment's
CUDA PyTorch 2.14.1+cu126 plus serving dependencies; no PyTorch build was
replaced or added there.

## Genuine-server rehearsal

Server command (from repository root):

```powershell
..\monsoon-gpu-venv\Scripts\python.exe serve.py --host 127.0.0.1 --port 8000
```

No `--dev-mock` flag or `MONSOON_DEV_MOCK` setting was used.  Server startup
logged the genuine artifact load, CPU warmup, and `MonsoonResCNN-1.0.0` ready
state.  The loaded root manifest architecture is `MonsoonResCNN` version
`1.0.0`; its actual checkpoint SHA-256 is
`502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.

Exact validator command:

```powershell
..\monsoon-validator-venv\Scripts\python.exe -m monsoon_r1.schema_validator http://localhost:8000
```

Exit code: **0**.

Complete validator result:

```text
health: OK
  [JSON lists (canonical)] no perturbation  OK   2.22s
  [JSON lists (canonical)] warm_ocean       OK   2.25s
  [JSON lists (canonical)] zeros            OK   2.27s
  [base64 (also tolerated)] no perturbation  OK   2.23s
  [base64 (also tolerated)] warm_ocean       OK   2.21s
  [base64 (also tolerated)] zeros            OK   2.23s
RESULT: all checks passed
```

The server access log records the health request and six successful
`/simulate` responses.  No warnings or failures were emitted during this
rehearsal.  Captured server and validator stdout/stderr are retained in
`reports/science/official_validator_*.log`.

The local server was stopped after the validator completed.  This rehearsal
did not train, modify model artifacts, or access the sealed test partition.
