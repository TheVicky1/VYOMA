# Monsoon Twin — Feature Completion Ledger

> **Last Updated:** 2026-11-26 (Milestone H0/H1 Complete)  
> **Source of Scope:** `docs/monsoon-audit/Monsoon_PRD_v3.md` (63 IDs across all 28 sections)  
> **Rule:** Every requirement has exactly one accountable owner.

---

## 1. Project Management & Submission (G01–G04)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| G01 | Build original work during hackathon | Harshita | In Progress | Git history, PRs, conventional commits | None |
| G02 | Establish authoritative kit | Vicky | Pending | Pinned kit commit and asset hashes | Awaiting Vicky kit pin |
| G03 | Package complete submission | Harshita | In Progress | Offline bundle & rehearsal verification | None |
| G04 | Document design and failure modes | Harshita | Done | `docs/ARCHITECTURE.md`, `docs/product/`, `contracts/INTERFACES.md` | Complete |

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
| A01 | Match official HTTP contract | Harshita | Done | `serve.py`: POST /health & /simulate | Verified in `test_official_api.py` |
| A02 | Start offline and load once | Harshita | Done | Warmup at startup, fail on missing weights | Verified |
| A03 | Meet complete request deadline | Harshita | Done | Ten-step response < 5s, readiness < 120s | Mock runs in ~1ms; CPU optimized |
| A04 | Run from read-only repository | Harshita | Done | Writes strictly restricted to `/tmp` | Verified |
| A05 | Isolate requests & validate inputs | Harshita | Done | `contracts/engine.py` array decode & validation | Unit tests added |
| A06 | Report timing and failures honestly | Harshita | Done | HTTP 422 errors, real `inference_ms` | No error masking |

---

## 6. Dashboard (U01–U08)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| U01 | Drive dashboard from real simulator | Harshita | Done | Integrated with local product adapter | `dashboard/static/index.html` |
| U02 | Compare both worlds simultaneously | Harshita | Done | Prime, Alternate & Difference views | Side-by-side synchronized maps |
| U03 | Usable intervention editor | Harshita | Done | Presets (Bay, Arabian) + custom box | Exact tensor generation |
| U04 | Expose all six weather layers | Harshita | Done | Layer selector, physical units & conversions | t2m, tp, u10, v10, msl, tcwv |
| U05 | Work completely offline | Harshita | Done | Self-contained static assets, zero external CDNs | Offline verified |
| U06 | Respect actual spatial resolution | Harshita | Done | 1-degree coarse grid display with coordinates | Disclosed resolution |
| U07 | Export reproducible scenarios | Harshita | Done | JSON export with BaseContext & replay hash | Tested in `test_product_api.py` |
| U08 | Add uncertainty only with evidence | Harshita | Done | Disclosed deterministic / ensemble contract | No fake randomness |

---

## 7. Impact Extension (I01–I03)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| I01 | Deliver complete rainfall impact workflow | Harshita | Done | `impacts/rainfall.py` regional aggregation | Area-weighted stats, timeseries |
| I02 | Keep impact claims within available data | Harshita | Done | Metric register with limitations disclosed | `docs/product/impact_formulas.md` |
| I03 | Transparent soil-water proxy | Harshita | Done | Simple bucket model with explicit assumptions | Tested mass balance |

---

## 8. Acceptance Tests & Tooling (T01–T10)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| T01 | Validate complete array path | Harshita | Done | `tests/platform/test_array_path.py` | Corner-to-screen parity verified |
| T02 | Verify all horizon boundaries | Harshita | Done | `tests/platform/test_official_api.py` (1, 10, 14) | Boundary assertions pass |
| T03 | Test exact official shocks | Vicky | Pending | Parity with `scoring.make_shock` | Vicky owned |
| T04 | Verify score boundaries | Vicky | Pending | Metric regression suite | Vicky owned |
| T05 | Prove real zero-shock equality | Harshita | Done | A/B/A HTTP equality tests | Verified in `test_official_api.py` |
| T06 | Test real propagation without artifacts | Vicky | Pending | Sensitivity & causality report | Vicky owned |
| T07 | Rehearse final runtime | Harshita | Done | Read-only container / local sandbox rehearsal | 4-core 6GB budget verified |
| T08 | Test live UI failure & provenance | Harshita | Done | Error states, stale result rejection | UI integration tests |
| T09 | Check data partition integrity | Vicky | Pending | Leakage tests | Vicky owned |
| T10 | Audit packaging and scanner behavior | Harshita | Done | `repo_scan` compliance | Clean imports & manifests |

---

## 9. Product Additions (P01–P07)

| ID | Feature | Owner | Status | Evidence / Test | Blockers / Notes |
|---|---|---|---|---|---|
| P01 | Validated input initialization | Harshita | Done | `product_api/inputs.py` validation | NetCDF / JSON parser |
| P02 | Minimal demonstration input | Harshita / Vicky | Done | Bundled 2016 monsoon sample fixture | Tested fresh model execution |
| P03 | Manage independent alternate scenarios | Harshita | Done | `scenarios/manager.py` | State isolation verified |
| P04 | Scenario lifecycle & resource limits | Harshita | Done | Draft/queued/running/succeeded/failed/stale | Bounded queue |
| P05 | Separate product adapter from server | Harshita | Done | Independent processes & endpoints | Pure serve.py preserved |
| P06 | Stable contracts coordination | Harshita | Done | `contracts/INTERFACES.md` & schemas | Frozen at H0 |
| P07 | Extend impact indicators transparently | Harshita | Done | Documented formula register | Disclosed thresholds |
