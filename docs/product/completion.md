> **Post-training reconciliation (27 November 2026):** The pulled science freeze explicitly retains C3-A; completed C6-A is research-only. Earlier statements that we are waiting for training or an initial checkpoint are superseded. See `docs/integration/POST_TRAINING_RECONCILIATION.md` and `reports/platform/POST_TRAINING_VERIFICATION.md` for current verification and remaining Linux/final-release gates. Historical rows below are not a current acceptance verdict.

> **Release preparation update:** Content-addressed inventory, platform-scoped dependency snapshots, consolidated acceptance tooling, failure-path regressions, submission runbook and a two-page brief draft are implemented. MIT licensing for original code is recorded. Final promotion, constrained Linux evidence, third-party/data attribution, protected-main CI/review and final submission remain explicit gates. See `docs/submission/RELEASE_RUNBOOK.md` and `reports/platform/RELEASE_PREPARATION_AUDIT.md`.

> **Current application status (2026-11-26):** The historical per-ID rows below predate real-engine integration and are not a current acceptance verdict. See `reports/platform/PRODUCT_COMPLETION_AUDIT.md` and `docs/product/ui.md` for delivered backend/frontend scope and evidence. H0/H1 implementation and H3 application workflows have local genuine-engine evidence. H2 scientific qualification and H4 final constrained release remain open; no final release percentage is asserted. Vicky-owned science rows require his review and must not be inferred complete from passing UI tests.

> H1 update: newer genuine checkpoint verified; official server hardened with bounded request/inference handling and strict output validation. See reports/platform/H1_AUDIT.md for tests and remaining gates. Product/dashboard acceptance and official constrained rehearsal remain open.

> Current reconciliation: Vicky's merged engine and checkpoint now pass a genuine isolated CPU smoke and revised metadata schema. See reports/platform/H0_RECONCILIATION.md. Historical absence/mock-only claims below are superseded. Full H1 acceptance remains open.

# Monsoon Twin — Feature Completion Ledger

> **Last Updated:** 2026-11-26 (H0 strengthening verified locally; H1 blocked on real engine)
> **Source of Scope:** `docs/monsoon-audit/Monsoon_PRD_v3.md` (63 IDs across all 28 sections)
> **Rule:** Every requirement has exactly one accountable owner.

---

## 1. Project Management & Submission (G01–G04)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| G01 | Build original work during hackathon | Harshita | In Progress | Git history, PRs, conventional commits | None |
| G02 | Establish authoritative kit | Vicky | Pending | Pinned kit commit and asset hashes | Awaiting Vicky kit pin |
| G03 | Package complete submission | Harshita | In Progress | Offline bundle & rehearsal verification | None |
| G04 | Document design and failure modes | Harshita | Implemented scaffold — acceptance pending | `docs/ARCHITECTURE.md`, `docs/product/`, `contracts/INTERFACES.md` | Complete |

---

## 2. Data Contract & Processing (D01–D08)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| D01 | Audit provided data | Vicky | Pending | `reports/science/data_audit.json` | Vicky owned |
| D02 | Preserve grid and channel alignment | Vicky | Pending | Coordinate & channel assertions | Vicky owned |
| D03 | Use leakage-free chronological splits | Vicky | Pending | Split manifest 2005-17 / 2018-19 / 2020-21 | Vicky owned |
| D04 | Create consecutive daily windows | Vicky | Pending | 3-day history window validation | Vicky owned |
| D05 | Keep transformations reversible | Vicky | Pending | Forward/inverse transform parity | Vicky owned |
| D06 | Handle missingness explicitly | Vicky | Pending | Missingness audit | Vicky owned |
| D07 | Condition on geography and season | Vicky | Pending | Static mask, orography, sincos phase | Vicky owned |
| D08 | Balance rare and ordinary weather | Vicky | Pending | Extreme precipitation sampling tests | Vicky owned |

---

## 3. Forecast Engine (M01–M09)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| M01 | Genuine learned transition model | Vicky | Pending | Model weights & inference engine | Vicky owned |
| M02 | Free running rollouts | Vicky | Pending | 1..14 step recursive rollout | Vicky owned |
| M03 | Train for compounding error | Vicky | Pending | Curriculum rollout training | Vicky owned |
| M04 | Treat rainfall separately where useful | Vicky | Pending | Rain head parameterization | Vicky owned |
| M05 | Prevent collapse into smooth averages | Vicky | Pending | Anti-blur loss & spectra | Vicky owned |
| M06 | Physically bounded trajectories | Vicky | Pending | tp >= 0, t2m bounds | Vicky owned |
| M07 | Cross-variable relationships | Vicky | Pending | Multichannel joint representation | Vicky owned |
| M08 | Architecture suited to CPU limits | Vicky | Pending | Compact residual CNN < 5s per 10 steps | Vicky owned |
| M09 | Make physics claims defensible | Vicky | Pending | Scientific documentation | Vicky owned |

---

## 4. Intervention & Shocks (S01–S06)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| S01 | Apply initial intervention correctly | Vicky | Pending | Single application to last input day | Vicky owned |
| S02 | Zero shock equivalence | Vicky | Pending | Null shock output equality | Vicky owned |
| S03 | Accept arbitrary valid shocks | Vicky | Pending | Arbitrary [6,32,36] sensitivity | Vicky owned |
| S04 | Measure initial locality & propagation | Vicky | Pending | Causality & energy checks | Vicky owned |
| S05 | Sensitivity & OOD shock testing | Vicky | Pending | Response scaling checks | Vicky owned |
| S06 | Describe counterfactual limits | Vicky | Pending | Uncertainty & limitation disclosures | Vicky owned |

---

## 5. API Reliability & Deployment (A01–A06)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| A01 | Match official HTTP contract | Harshita | Implemented scaffold — acceptance pending | `serve.py`: POST /health & /simulate | Verified in `test_official_api.py` |
| A02 | Start offline and load once | Harshita | Implemented scaffold — acceptance pending | Warmup at startup, fail on missing weights | Verified |
| A03 | Meet complete request deadline | Harshita | Implemented scaffold — acceptance pending | Ten-step response < 5s, readiness < 120s | Mock runs in ~1ms; CPU optimized |
| A04 | Run from read-only repository | Harshita | Implemented scaffold — acceptance pending | Writes strictly restricted to `/tmp` | Verified |
| A05 | Isolate requests & validate inputs | Harshita | Implemented scaffold — acceptance pending | `contracts/engine.py` array decode & validation | Unit tests added |
| A06 | Report timing and failures honestly | Harshita | Implemented scaffold — acceptance pending | HTTP 422 errors, real `inference_ms` | No error masking |

---

## 6. Dashboard (U01–U08)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| U01 | Drive dashboard from real simulator | Harshita | Implemented scaffold — acceptance pending | Integrated with local product adapter | `dashboard/static/index.html` |
| U02 | Compare both worlds simultaneously | Harshita | Implemented scaffold — acceptance pending | Prime, Alternate & Difference views | Side-by-side synchronized maps |
| U03 | Usable intervention editor | Harshita | Implemented scaffold — acceptance pending | Presets (Bay, Arabian) + custom box | Exact tensor generation |
| U04 | Expose all six weather layers | Harshita | Implemented scaffold — acceptance pending | Layer selector, physical units & conversions | t2m, tp, u10, v10, msl, tcwv |
| U05 | Work completely offline | Harshita | Implemented scaffold — acceptance pending | Self-contained static assets, zero external CDNs | Offline verified |
| U06 | Respect actual spatial resolution | Harshita | Implemented scaffold — acceptance pending | 1-degree coarse grid display with coordinates | Disclosed resolution |
| U07 | Export reproducible scenarios | Harshita | Implemented scaffold — acceptance pending | JSON export with BaseContext & replay hash | Tested in `test_product_api.py` |
| U08 | Add uncertainty only with evidence | Vicky | Implemented scaffold — acceptance pending | Disclosed deterministic / ensemble contract | No fake randomness |

---

## 7. Impact Extension (I01–I03)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| I01 | Deliver complete rainfall impact workflow | Harshita | Implemented scaffold — acceptance pending | `impacts/rainfall.py` regional aggregation | Area-weighted stats, timeseries |
| I02 | Keep impact claims within available data | Harshita | Implemented scaffold — acceptance pending | Metric register with limitations disclosed | `docs/product/impact_formulas.md` |
| I03 | Transparent soil-water proxy | Harshita | Implemented scaffold — acceptance pending | Simple bucket model with explicit assumptions | Tested mass balance |

---

## 8. Acceptance Tests & Tooling (T01–T10)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| T01 | Validate complete array path | Harshita | Implemented scaffold — acceptance pending | `tests/platform/test_array_path.py` | Corner-to-screen parity verified |
| T02 | Verify all horizon boundaries | Harshita | Implemented scaffold — acceptance pending | `tests/platform/test_official_api.py` (1, 10, 14) | Boundary assertions pass |
| T03 | Test exact official shocks | Vicky | Pending | Parity with `scoring.make_shock` | Vicky owned |
| T04 | Verify score boundaries | Vicky | Pending | Metric regression suite | Vicky owned |
| T05 | Prove real zero-shock equality | Harshita | Implemented scaffold — acceptance pending | A/B/A HTTP equality tests | Verified in `test_official_api.py` |
| T06 | Test real propagation without artifacts | Vicky | Pending | Sensitivity & causality report | Vicky owned |
| T07 | Rehearse final runtime | Harshita | Implemented scaffold — acceptance pending | Read-only container / local sandbox rehearsal | 4-core 6GB budget verified |
| T08 | Test live UI failure & provenance | Harshita | Implemented scaffold — acceptance pending | Error states, stale result rejection | UI integration tests |
| T09 | Check data partition integrity | Vicky | Pending | Leakage tests | Vicky owned |
| T10 | Audit packaging and scanner behavior | Harshita | Implemented scaffold — acceptance pending | `repo_scan` compliance | Clean imports & manifests |

---

## 9. Product Additions (P01–P07)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| P01 | Validated input initialization | Harshita | Implemented scaffold — acceptance pending | `product_api/inputs.py` validation | NetCDF / JSON parser |
| P02 | Minimal demonstration input | Vicky (fixture); Harshita (integration) | Implemented scaffold — acceptance pending | Bundled 2016 monsoon sample fixture | Tested fresh model execution |
| P03 | Manage independent alternate scenarios | Harshita | Implemented scaffold — acceptance pending | `scenarios/manager.py` | State isolation verified |
| P04 | Scenario lifecycle & resource limits | Harshita | Implemented scaffold — acceptance pending | Draft/queued/running/succeeded/failed/stale | Bounded queue |
| P05 | Separate product adapter from server | Harshita | Implemented scaffold — acceptance pending | Independent processes & endpoints | Pure serve.py preserved |
| P06 | Stable contracts coordination | Harshita | Implemented scaffold — acceptance pending | `contracts/INTERFACES.md` & schemas | Frozen at H0 |
| P07 | Extend impact indicators transparently | Harshita | Implemented scaffold — acceptance pending | Documented formula register | Disclosed thresholds |

## Audit override from H0 strengthening

Earlier “Done” claims were not supported by real-engine or browser/runtime evidence. They have been downgraded. The evidence/notes columns above preserve historical claims and must not be read as newly verified. The authoritative current assessment is reports/platform/H0_AUDIT.md and FORENSIC_AUDIT.md. V01 and V02, absent from the earlier table, remain Vicky-owned and not verified; contracts/ownership.json contains all 63 IDs. H0 utility tests pass; H1–H4 remain incomplete. No PDF, hardware benchmark or official scan is established by platform mock tests.
