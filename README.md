# Monsoon Twin

Offline daily Indian weather simulation with genuine learned inference and model-conditioned interventions. Coarse one-degree outputs are not official flood/agricultural warnings.

## Local setup

Use Python3.11 or newer; Python3.12 is the tested security/rehearsal reference. Create an isolated environment, upgrade pip, and install root requirements. Never download models at runtime. Vicky's complete checkpoint, manifest, transforms and static fields must be present and hash-compatible.

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python serve.py --port 8000
```

In another terminal using the same environment:

```bash
python -m dashboard.serve_dashboard
```

Open http://127.0.0.1:8080. Product service stays local, uses one official HTTP engine and does not load a second checkpoint. Random context tokens are not public-user authentication. Do not expose this local demo publicly without a separate deployment security review.

## Inputs and replay

Use the genuine bundled training sample, canonical three-day physical JSON, or a three-day NetCDF file under8MiB. NetCDF must match official coordinates/channel order and data(time,channel,lat,lon) with explicit combined physical-unit metadata; no silent regridding or unit inference. Whole multi-year archives are not uploads. Replay JSON includes inputs and model identity, verifies integrity and freshly executes Prime; alternates rerun on demand. Changing model artifacts requires restarting services and creating compatible contexts.

## Verification

See reports/platform for exact test scope and remaining gates. `scripts/platform/smoke_real_engine.py` checks genuine metadata/artifact hashes, physical rollouts and deterministic null. `scripts/platform/check_product_http.py` checks separate real HTTP services. `tests/e2e/audit_repairs.cjs` checks the actual local climate dashboard using Playwright/Chrome configured by the runner. Scientific training/evaluation is documented under docs/science and VICKY_TASKS.md. Platform ownership is HARSHITA_TASKS.md.

Docker instructions for constrained Linux rehearsal are docs/product/VICKY_DOCKER_REHEARSAL.md. The Dockerfile is a local test aid; organizer submission remains root serve.py. No hidden qualification or absence-of-all-vulnerabilities guarantee follows from unit tests or scanner scores.

The independent vyoma-frontend marketing tree is not the climate client served here and is not part of required offline operation. Its external fonts/forms and content require review before any separate publication.

### Release preparation and acceptance

The current application is locally tested, not a final qualified submission. See [release runbook](docs/submission/RELEASE_RUNBOOK.md), [checklist](docs/submission/CHECKLIST.md), [demo/recovery guide](docs/submission/DEMO_AND_TROUBLESHOOTING.md) and [attribution review](docs/submission/ATTRIBUTION.md). The two-page [brief draft](docs/submission/Monsoon_Twin_Brief_DRAFT.pdf) reflects the committed C3-A retain decision; final release evidence and brief approval remain required.

```sh
python scripts/platform/prepare_official.py --output /tmp/monsoon-official
python scripts/platform/accept_release.py --output /tmp/monsoon-acceptance-001 --official-dir /tmp/monsoon-official
```

Preparation downloads digest-checked pinned official sources. Acceptance uses local sources and genuine artifacts, records blocked gates explicitly and never installs a browser. Provide Node and `PLAYWRIGHT_MODULE` for browser checks. A development exit0 with `status=partial` is not final acceptance. Use `--final` only from a clean committed checkout with reviewed final evidence; see the runbook. Direct standalone smoke tools accept `MONSOON_EVIDENCE_DIR` to write outside a read-only repository. macOS dependency snapshots are explicitly platform-scoped; Linux lock/rehearsal evidence must come from Linux.

## Post-training production decision

Vicky's completed research freeze retains C3-A; C6-A is not promoted. Use [current integration instructions](docs/integration/POST_TRAINING_RECONCILIATION.md), which reconcile the older frontend/LAN handoffs with the merged HTTP adapter, explicit CORS and replay APIs. Current verification evidence and remaining phase gates are recorded in reports/platform/POST_TRAINING_VERIFICATION.md.
