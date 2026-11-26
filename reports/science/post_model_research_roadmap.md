# Post-model research roadmap

All work below leaves model weights and production inference selection intact.

## Critical before submission

1. **Two-page evidence brief:** mandatory brief absent. Use a PDF/source under `docs/` or `reports/`, supported C3-A metrics, and demo screenshots. Acceptance: exactly two pages, C3-A identified as production, no unsupported C6 claim. No weight/inference change.

2. **Offline reproducibility rehearsal:** document a fresh environment that loads root artifacts and passes the official validator without mock mode or runtime network calls. Likely files: README and dependency/serve instructions. No weight/inference change.

3. **Baseline/intervention demo:** improve `dashboard/`, `product_api/`, and `scenarios/` so users can load bundled input, run prime plus an approved intervention, and compare maps with units and uncertainty language. No weight/inference change.

## High-value improvements

4. **Spatial interpretability:** add channel/lead selection and baseline/alternate/difference maps with fixed legends. Modules: dashboard/product API; dependency: existing coordinate metadata; acceptance: localized differences are inspectable. No weight/inference change.

5. **Validity/stability explanations:** expose null, localized, no-teleport, and physical-valid diagnostics in scenarios/UI/docs as model diagnostics rather than causal proof. Modules: `scenarios/manager.py`, `impacts/`, dashboard. No weight/inference change.

6. **Operational readiness evidence:** record cold start, 10-step latency, output size, and corrupt-artifact failure behavior. Modules: serving benchmark/report/README. No weight/inference change.

## Optional polish

7. **Scenario replay export:** integrity-hashed scenario export/import with input provenance. Modules: scenario manager/product API/docs. No weight/inference change.

8. **Decision-documentation cleanup:** make C3-A incumbent and C5-A/C6-A non-promoted status explicit in README, decision records, and science index. No weight/inference change.
