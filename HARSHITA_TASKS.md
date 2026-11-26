# Harshita work assignment

> Repository: https://github.com/TheVicky1/DevForge
> Assigned implementation owner: **Harshita**
> Read this file and `docs/monsoon-audit/Monsoon_PRD_v3.md`, then begin the ordered tasks below. This file is an instruction to implement your assigned scope, not merely propose a plan.

## First message to your coding LLM

```text
You are implementing Monsoon Twin in TheVicky1/DevForge as Harshita's coding agent.
Read HARSHITA_TASKS.md, docs/monsoon-audit/Monsoon_PRD_v3.md and docs/CONTRIBUTING.md.
Implement only this owner's files and tasks. Start with the first handoff gate,
then keep implementing and testing the owned scope. Preserve the agreed engine
and HTTP interfaces. Do not edit the teammate's implementation or invent
checkpoints, metrics or finished training. Report actual blockers explicitly.
Follow the protected-main PR workflow.
```

## Repository-specific starting conditions

- The inspected repository currently has workflow/configuration scaffolding and draft architecture docs, with no implemented model or product tree. Do not assume those implementations exist. Reinspect the checkout when starting; teammates may have added files since this plan.
- Follow `docs/CONTRIBUTING.md`: never push directly to main, create a feature branch from updated main, use Conventional Commit PR titles, fill the PR template, pass required checks and resolve review conversations. Do not reset another person's uncommitted changes.
- Harshita owns existing root/workflow files, `docs/ARCHITECTURE.md`, `docs/README.md`, `docs/CONTRIBUTING.md`, `.env.example` and integration configuration. Vicky supplies science documentation through `docs/science/` instead of editing these shared files.
- Inspect existing CI before implementation. Harshita updates placeholder CI assumptions to the actual Python/frontend structure while preserving meaningful checks; Vicky supplies science commands. No external hosting or database is needed for the official evaluation.
- These files and the PRD are local repository files; before a teammate starts from GitHub, ensure the planning files are included in a normal reviewed PR. Their presence locally does not mean they have been pushed.


You own the benchmark server, complete live product, scenario and impact workflows, integration, packaging and final submission. Vicky owns data, model training and scientific engine. You should start the server contract and UI shell immediately while Vicky trains, then switch to the real engine at H1.

# Shared execution agreement

Source of scope: `docs/monsoon-audit/Monsoon_PRD_v3.md`, all 28 sections. These assignments supplement the PRD; they do not replace its exact rules or scientific limitations. “You” in ownership tables means Harshita; “Vicky” means Vicky. In the personal implementation packages, “you” addresses the named file owner. No experience preference was supplied, so the split is by dependency boundary: **Vicky owns data, learned simulation and scientific evidence; you own the server, product, integration and submission.** Neither person is a frontend-only contributor.

Every requirement has exactly one accountable owner. Another person may provide a test fixture, review, or data without editing the owner’s files. Ownership is not permission to skip cross-layer acceptance checks. Optional P2 features are allocated too; they remain lower priority and may be explicitly deferred rather than represented as completed. This plan allocates all scope; it cannot guarantee a model will achieve hidden qualification.

## Exclusive file ownership

| Owner | Exclusive paths |
| --- | --- |
| Vicky | `models/**`, `training/**`, `data_tools/**`, `inference/**`, `evaluation/**`, `configs/ml/**`, `artifacts/**`, `checkpoints/**`, `tests/science/**`, `reports/science/**`, `docs/science/**`, `requirements/science.txt`, `requirements/engine.txt`, `scripts/science/**`, `demo_inputs/**` |
| Harshita | `serve.py`, `product_api/**`, `scenarios/**`, `impacts/**`, `dashboard/**`, `contracts/**`, `tests/platform/**`, `tests/e2e/**`, `scripts/platform/**`, `reports/platform/**`, `docs/product/**`, `docs/submission/**`, `configs/platform/**`, `.github/**`, root `README.md`, `.gitignore`, `.gitattributes`, `LICENSE`, `NOTICE`, `requirements.txt`, `requirements/platform.txt`, `requirements/dev.txt`, `pyproject.toml`, optional rehearsal `Dockerfile`, root launch/build files |

Existing planning documents remain read-only during implementation unless you update them through a dedicated planning change. New unlisted paths default to **Harshita** until a written ownership change; this prevents unowned files. Do not both create a root `utils.py`, schema, test configuration, or package initializer. Initializers inside a tree belong to that tree’s owner. Preserve existing repository instructions and files; this document is a plan, not authorization to replace them.

Vicky owns the single model artifact manifest, static arrays, transforms, all checkpoint binaries and their promotion. You own root dependency composition, CI and launch wiring. Vicky supplies exact engine runtime pins in `requirements/engine.txt`; training-only packages go in `requirements/science.txt`. You compose the root serving environment from engine and platform pins; scientific evaluation has its own development environment. No plotting, training or download import may enter the serving dependency closure. Frontend dependencies stay under dashboard. If package versions conflict, you own the resolution and Vicky reruns engine tests; neither silently changes the other’s pin file.

## Shared interfaces to freeze before substantial implementation

You create `contracts/INTERFACES.md` and versioned JSON schemas; Vicky reviews them before first integration. Contract changes are edited only by you, with a migration note and updated consumers. Official POST `/health` and `/simulate` are immutable; internal adapters may change only through versioned handoff.

1. **Scientific engine:** `inference.engine.load_engine(artifact_dir, device="cpu") -> ClimateEngine`. Returned engine exposes `metadata()` and `rollout(history_physical, phase, steps, delta_physical=None) -> numpy.ndarray`. History is float32 `[3,6,32,36]`, phase two finite numbers `[sin,cos]`, delta physical float32 `[6,32,36]` or None, result float32 `[steps,6,32,36]`. Engine validates assumptions, copies request history, applies delta exactly once to the last day, performs normalization, phase progression and inverse transforms. You must **not** apply delta in HTTP code as well. Caller and callee agree that rollout consumes source-day phase then advances after predicting each day.
2. **Engine metadata:** schema version, model name/hash, transform version, grid hash, channels, units, latitudes, longitudes, context=3 and supported horizon 1–14. Artifact manifest is authored only by Vicky; product metadata copies it without inventing a second source. No training dates are used for runtime lookup.
3. **Inputs:** canonical nested lists at official boundary; API additionally decodes kit-compatible base64. No dates, login, upload IDs or scenario names required by official API. Product upload resolves to the same three-day history and phase. No UI conversion changes K or Pa on the wire.
4. **Interventions:** you own product delta construction and geography selection; Vicky owns engine application and official metric fixtures. Product builders emit tensors only; they never simulate weather. Match exact official preset masks and values using conformance fixtures. No duplicate physical perturbation application.
5. **Product orchestration:** product adapter calls official `/simulate` on a fixed local service address. It must not import a second checkpoint or implement a second forecast loop. This preserves live coupling and a single loaded model. You own a separate product process and browser adapter. The benchmark server starts independently of either.
6. **Scientific reports:** Vicky emits `reports/science/summary.json` with report schema_version, checkpoint hash, dataset/split hashes, evaluation code ref, per-lead/per-channel physical RMSE and skills, rain contingency counts/CSI, variance ratios, shock measurements, ablations and limitations. Nonfinite metrics become JSON null with reason, never NaN. You render these as recorded validation evidence and label them separately from live scenario diagnostics. You own the report schema in contracts; Vicky owns report generation.
7. **Region/impact interface:** region mask `[32,36]` contains finite inclusion fractions 0..1. You own cosine-latitude weighting, impact formulas and their tests. Vicky reviews scientific assumptions without editing the implementation. Empty/zero-weight regions produce an explicit error, never divide-by-zero.
8. **Replay identity:** canonical numeric hashing is frozen in contracts: normalize arrays to contiguous little-endian float32 bytes, include shape and schema version; hash tensor bytes and explicit phase/horizon/model/transform/grid identifiers. Do not hash arbitrary browser JSON formatting. You implement product hashing; Vicky exposes artifact hashes. Comparisons require matching context and current scenario revisions.

## Parallel start and handoffs

| Gate | Vicky produces | You produce | Merge gate |
| --- | --- | --- | --- |
| H0 contract freeze | Engine signature and manifest/report review; pinned source notes | Contracts, owned directories, dependency composition skeleton, HTTP schemas | Both review formats; no checkpoint required |
| H1 first integration | Small genuine trained checkpoint, static fields, transforms, engine and smoke input | Official API, decoding/validation, health lifecycle, product client shell | First real ten-step call; no persistence accepted as final engine |
| H2 qualification evidence | Baselines, recursive skill, official shock checks, blur/range report | Validator run, direct horizons 1/10/14, HTTP isolation and timing | Failures assigned by layer; no claim of hidden qualification |
| H3 live product | Stable promoted checkpoint, demo input, metadata, scientific summary | Upload, scenario editor, maps, rainfall impact, export/replay | New arbitrary shock drives live model and indicators |
| H4 release | Frozen artifacts, measured science report, page-one brief content | Clean-clone offline rehearsal, scanner, final PDF, README and deadline commit | All mandatory gates evidenced on same commit/checkpoint |

Until H1, you may develop against explicit synthetic fixtures and a development mock under `tests/platform/fixtures/` only. The mock must have a visible development banner, never be the default serve path, never count as forecast skill, and be absent or disabled in production. Vicky can train and evaluate without the HTTP server; you can build UI and impact math without waiting for training. Live acceptance begins only with real engine output.

## Merge and change protocol

- Use separate branches such as `feat/vicky-science` and `feat/harshita-platform`; no simultaneous edits to main. These are suggested names, not commands already executed.
- You own merging to the integration branch. Merge small complete features, science engine before the server consumer when necessary. Vicky owns fixes in scientific files even if a platform test exposed them.
- Each handoff includes commit, changed owned paths, test commands/results, artifact hashes, interface version, limitations and required follow-up. Do not overwrite checkpoints in place during an active benchmark; promote atomically between runs and restart the engine deliberately.
- Before merging, rebase or update against the current integration branch and rerun affected checks. Never resolve conflicts in the other owner’s source by guessing. Request a targeted owner patch. File ownership reduces text conflicts; schemas and integration tests address behavioral conflicts.
- You alone edit root README, dependencies, CI, contract files and final submission PDF. Vicky supplies science content in owned docs. Both review the final release, but you are accountable for submission. No `both` ownership or unassigned `someone should` tasks.
- Blockers are explicit: missing data/compute/artifacts, failed skill or unclear organizer rules get an owner and status. Passing a mock or a static scanner does not close them. You own organizer questions and decision log; Vicky supplies technical evidence.

## Priority and optional work policy

Implement P0 first, then P1 features after integration is stable. P2 uncertainty and soil-water work has named owners below; owner records either implemented with tests or explicitly deferred with reason in their report. P2 deferral does not mean a mandatory task is dropped. Marketing site, authentication, database, high-resolution downscaling and operational flood/crop claims are outside committed scope. No new feature may consume qualification effort without updating scope through you.

## Your implementation packages

### Y1 Establish contracts repository and integration ownership

Give both people stable boundaries so they can work at the same time.

**Files you own:** `contracts/**`, `.github/**`, root configuration, `docs/product/decisions.md`, `docs/product/completion.md`

**Implementation checklist**

- Create or configure the public event repository without erasing history. Record originality evidence, official source links, deadline/timezone and unresolved organizer decisions. Pin kit commit and asset manifest supplied by Vicky.
- Create shared interfaces, scientific report schema, product error schema, metadata shape and version policy. Vicky reviews engine/manifest contract. No implementation may depend on guessed statistics or nonexistent weights.
- Set root dependency composition, CI job ownership and directory rules. Engine runtime pins are Vicky-owned; platform pins yours. Keep training/evaluation dependencies separate from official serving imports.
- Maintain all 63 PRD IDs in completion ledger with owner, state, tests, evidence and blockers. Include unnumbered section responsibilities and optional decisions.
- Own organizer communication, change decisions, root README and final merging. Document simple install/train/evaluate/serve/dashboard commands using exact working environments.

**Done when:** Both owners can create features without overlapping paths; schema examples and handoff checks are agreed.

**Handoff:** H0 contract files and repository conventions; send interface change proposals before editing consumers.

### Y2 Implement the official benchmark API

The grader needs an exact reliable HTTP wrapper around Vicky’s model.

**Files you own:** `serve.py`, `tests/platform/test_official_api.py`, `configs/platform/**`, `requirements/platform.txt`

**Implementation checklist**

- Import only Vicky’s public inference engine and serving dependencies. Start with python serve.py --port 8000 on 0.0.0.0. Independent of frontend/product service.
- Load and warm engine once before ready. POST health returns status ready/model_name only after successful startup; missing artifacts stop startup. No implicit demo/persistence fallback.
- POST simulate validates canonical list or kit base64 history/delta, finite phase, shapes and integer horizons 1–14. Reject bool/fractional steps and malformed arrays. Use bounded safe decoding and typed error mapping.
- Pass physical history and delta unchanged to engine; never apply shock again or normalize in HTTP layer. Return finite physical nested lists and honest inference_ms.
- Enforce no redirects, correct next-day indexing, exact output shape, rain>=0, valid temperature and response below80 MiB. Request failures must not be HTTP200 fake success.
- Own T02 and HTTP portion of T05; direct tests for1/10/14 because official client assumes10. Test A/B/A, concurrency isolation, corrupt/missing artifacts and no mutation with Vicky fixtures.
- Run official schema validator unchanged, including both input formats. Its pass does not prove null equality or forecast skill. Keep full external request timing distinct from engine timing.

**Done when:** Real checkpoint passes validator, horizon/errors/isolation checks and readiness deadlines; no dependence on product APIs.

**Handoff:** H1 server integration; H2 validator transcript and HTTP null/timing tests. Route engine defects to Vicky with reproducer.

### Y3 Build product adapter input loading and scenarios

Users need to load weather and run independent experiments safely.

**Files you own:** `product_api/**`, `scenarios/**`, `contracts/product/**`, `tests/platform/test_scenarios*`

**Implementation checklist**

- Create separate product service calling local official simulate. Implement metadata, input validation, scenario create/run/status, comparison, impact access and export/replay contracts. Do not load a second model.
- Accept bounded JSON or compatible NetCDF input with explicit grid/channels/units validation and exactly three consecutive selected days. Reject incompatible grids, nonfinite data and ambiguous units. Parse uploads outside inference dependency closure and write only /tmp.
- Load Vicky’s demo input through same validation path. Display provenance and dates/phase; demo forecasts always require fresh model calls. Official inputs never fall back to demo.
- Implement arbitrary region/channel physical delta editor backend and exact Bay/Arabian presets. Validate against Vicky’s conformance fixtures; preserve signed wind semantics, rectangle support and no extra mask.
- Implement immutable BaseContext, ScenarioConfig and ScenarioRun; initial support Prime plus up to3 alternates, no chained scenarios. Hash canonical numeric representation and compare matching contexts only.
- Implement draft/queued/running/succeeded/failed/stale lifecycle, revision invalidation, idempotent submit and late-response protection. Bound queue/memory; one active product inference initially. No unlimited request fanout.
- Ensure product runs cannot consume benchmark budget unexpectedly: benchmark server runs alone during automated evaluation; product service stopped then. If simultaneous demo requests exist, serialize product calls and show queue; never change official deadline.
- Export complete raw inputs/phase/delta/horizon/artifact identity/output and replay deterministically. No server path traversal, executable uploads or full tensor logging.

**Done when:** P01 P03 P04 P05 work end-to-end with real server; revisions isolated, results reproducible, errors honest and resources bounded.

**Handoff:** H3 versioned product API and scenario examples; Vicky reviews tensor application parity only.

### Y4 Implement rainfall impact and transparent optional indicators

Turn model rainfall into understandable regional comparisons.

**Files you own:** `impacts/**`, `tests/platform/test_impacts.py`, `docs/product/impact_formulas.md`

**Implementation checklist**

- Implement cell inclusion fractions, latitude area weights, empty-region errors and disclosed coast/ocean inclusion. Distinguish area-weighted means, event fractions and precipitation volumes.
- Calculate daily regional mean rain, cumulative mm, selected-cell distribution, heavy/low-rain days, max daily rain, grid fractions and Prime/alternate differences from returned physical fields.
- Use strict>10 for benchmark-related event label; user thresholds are separate. Define low-rain/temperature exposure thresholds explicitly. Temperature is daily mean; never official daily-maximum heatwave classification.
- Create metric register with inputs/formulas/units/thresholds/limits. No crop yield, flood depth, affected population, relative humidity or calibrated probability claims from unsupported variables.
- Own optional P07 streak indicators: reset sequences correctly and distinguish regional mean events from local cell fractions. Seasonal anomaly needs Vicky’s compatible seasonal baseline; branch difference alone is not anomaly.
- Own optional I03 soil-water proxy implementation/tests/docs if scheduled. Expose assumed initial storage/capacity/ET/drainage; ask Vicky to review equations. Otherwise explicitly defer with reason, no fabricated precision.

**Done when:** Analytic synthetic rainfall and region tests pass; live shock changes recalculate all indicators; scientific assumptions reviewed by Vicky.

**Handoff:** H3 impact payload/formula documentation to frontend; final impact explanation for brief page2.

### Y5 Build the complete offline dashboard

Make the real model and its differences easy to inspect.

**Files you own:** `dashboard/**`, `tests/e2e/**`, `docs/product/ui.md`

**Implementation checklist**

- Implement initialization screen, demo/upload paths, phase/horizon context, six layers, north-up grid rendering, cell inspector, legends and one-degree resolution disclosure. No remote tiles/fonts/CDNs.
- Implement Prime/alternate/difference maps with synchronized timeline and variable selection; common absolute scales, zero-centred difference scale and raw value correctness. Display K→C and Pa→hPa conversions only in UI.
- Build region drawing, channel and physical amplitude controls, actual tensor preview, presets/reset and multiple independent scenario comparison. No animated fake shock propagation.
- Expose draft/queue/run/failure/stale states; prevent late/stale data appearing current. Show run/model identity, latency and failure details. Keyboard-readable controls, labelled units and legible color legends; do not rely only on color.
- Build rainfall stress view, regional curves, accumulation differences, event indicators and assumptions. Connect to actual product computations, no duplicate incompatible formulas in UI.
- Build scientific observatory from Vicky’s report schema with per-lead/channel errors, rain metrics, structure/shock diagnostics, ablations and limits. Clearly label recorded validation versus current live sensitivity. Do not show live RMSE without future truth.
- Own UI display for optional U08 only after Vicky supplies validated ensemble contract. Never generate random uncertainty bands. Keep model official deterministic path unchanged.
- Implement export/replay UI and full offline smoke test with empty caches. Own T08 and full T01 marker-to-screen test; Vicky provides science marker fixture.

**Done when:** Fresh offline browser demo accepts new arbitrary intervention and displays actual model output/impact, correct orientation/units and honest errors.

**Handoff:** H3 working product demo and evidence; H4 screenshots and demo script for page2.

### Y6 Own integration reliability packaging and final submission

Make the exact final repository run under judge constraints.

**Files you own:** `scripts/platform/**`, `reports/platform/**`, `tests/platform/**`, `.github/**`, root launch/dependencies/README, `docs/submission/**`

**Implementation checklist**

- Own G01 G03 G04 A01–A06 and T01 T02 T05 T07 T08 T10 closure. Run real full-system suite after each promoted checkpoint; Vicky owns engine repairs.
- Rehearse fresh clone with resolved LFS weights, no caches, read-only mount, /tmp-only writes, network isolation, four cores sixGB CPU. Use validator inside isolated container or correct local harness; do not assume network-none port publishing works.
- Measure cold readiness and complete HTTP parsing/model/serialization/transfer time. Ten-step responses each<5s, readiness<=120s, response<80MiB, no redirects. Record hardware,p50,p95,max,RSS and request count. Keep engine and full HTTP timing separate.
- Run unchanged repo_scan against final exact tree. Inspect inference_files, code-health and every warning. Target genuine full score without dummy checkpoints or source obfuscation; have Vicky fix owned issues.
- Assemble root serving dependencies, optional local rehearsal container and offline dashboard build. Bundled extra dependencies must be importable with no runtime installation. Keep final artifacts size conservative and remove weather archives/redundant binaries.
- Assemble LICENSE/NOTICE from Vicky and platform/frontend attribution. Root README covers training, evaluation, API, product, artifacts, commands, limitations and accepted data formats.
- Compose maximum two-page brief: Vicky supplies page1 science; you write page2 visualization/impact and own final layout/render. Verify every result matches frozen checkpoint.
- Create final submission checklist, public repository URL, final commit/hash inventory, deadline and timezone record. You submit required repository and PDF; optional demo recording is yours only if useful or requested. Rehearse new live judge-selected shock and questions.
- Ensure temporary mocks, future data, external weather calls, stale scientific claims and runtime cache dependencies are absent. Record every optional feature as implemented/evidenced or explicitly deferred.

**Done when:** Exact final commit runs offline and passes all mandatory evidence checks; both review, you submit and record confirmation.

**Handoff:** H4 final release evidence, PDF, submission URL/commit and remaining known limitations.

## Your start order

1. Create H0 contracts, ownership ledger and root setup; ask Vicky to review engine/report schemas.
2. Build official API and product/UI skeleton against conspicuous test fixtures while Vicky trains.
3. Integrate real engine at H1; run validator and HTTP acceptance checks immediately.
4. Finish uploads, scenarios, impact and live dashboard while Vicky improves/evaluates model.
5. Run final sandbox/scanner/e2e suite; assemble brief and submit exact frozen commit.

## Failure routing

HTTP format, base64, readiness, request limit, upload, scenario state, map orientation, impact math, CORS, root dependency composition, packaging and submission failures are yours. Model accuracy, transforms, recurrent dynamics, checkpoint validity, scientific locality and engine compute issues go to Vicky. For combined latency failures you own profiling and external deadline, Vicky owns engine optimization. Never patch the other owner’s files directly to make a test green.

## Complete PRD feature ownership matrix

The primary owner closes the requirement; dependencies appear in the task packages below.

| ID | Requirement | Accountable owner |
| --- | --- | --- |
| G01 | Build original work during the hackathon | Harshita |
| G02 | Establish the authoritative kit | Vicky |
| G03 | Package the complete submission | Harshita |
| G04 | Document design and failure modes | Harshita |
| D01 | Audit the provided data | Vicky |
| D02 | Preserve grid and channel alignment | Vicky |
| D03 | Use leakage free chronological splits | Vicky |
| D04 | Create consecutive daily windows | Vicky |
| D05 | Keep transformations reversible | Vicky |
| D06 | Handle missingness explicitly | Vicky |
| D07 | Condition on geography and season | Vicky |
| D08 | Balance rare and ordinary weather | Vicky |
| M01 | Build a genuine learned transition model | Vicky |
| M02 | Perform free running rollouts | Vicky |
| M03 | Train for compounding error | Vicky |
| M04 | Treat rainfall separately where useful | Vicky |
| M05 | Prevent collapse into smooth averages | Vicky |
| M06 | Keep trajectories physically bounded | Vicky |
| M07 | Model cross variable relationships | Vicky |
| M08 | Use an architecture suited to CPU limits | Vicky |
| M09 | Make physics claims defensible | Vicky |
| S01 | Apply the initial intervention correctly | Vicky |
| S02 | Guarantee zero shock equivalence | Vicky |
| S03 | Accept arbitrary valid shocks | Vicky |
| S04 | Measure initial locality and evolving propagation | Vicky |
| S05 | Test sensitivity and out of distribution shocks | Vicky |
| S06 | Describe counterfactual limits honestly | Vicky |
| A01 | Match the official HTTP contract | Harshita |
| A02 | Start offline and load once | Harshita |
| A03 | Meet the complete request deadline | Harshita |
| A04 | Run from a read only repository | Harshita |
| A05 | Isolate requests and validate inputs | Harshita |
| A06 | Report timing and failures honestly | Harshita |
| U01 | Drive the dashboard from the real simulator | Harshita |
| U02 | Compare both worlds at the same time | Harshita |
| U03 | Provide a usable intervention editor | Harshita |
| U04 | Expose all six weather layers | Harshita |
| U05 | Work completely offline | Harshita |
| U06 | Respect the actual spatial resolution | Harshita |
| U07 | Export reproducible scenarios | Harshita |
| U08 | Add uncertainty only with evidence | Harshita |
| I01 | Deliver one complete rainfall impact workflow | Harshita |
| I02 | Keep impact claims within available data | Harshita |
| I03 | Use optional soil water proxies transparently | Harshita |
| V01 | Build a trustworthy local benchmark | Vicky |
| V02 | Keep evidence for architectural additions | Vicky |
| T01 | Validate the complete array path | Harshita |
| T02 | Verify all horizon boundaries | Harshita |
| T03 | Test exact official shocks | Vicky |
| T04 | Verify score boundaries | Vicky |
| T05 | Prove real zero shock equality | Harshita |
| T06 | Test real propagation without artifacts | Vicky |
| T07 | Rehearse final runtime | Harshita |
| T08 | Test live UI failure and provenance | Harshita |
| T09 | Check data partition integrity | Vicky |
| T10 | Audit packaging and scanner behavior | Harshita |
| P01 | Provide a validated input initialization workflow | Harshita |
| P02 | Include a minimal demonstration input | Vicky |
| P03 | Manage independent alternate scenarios | Harshita |
| P04 | Define scenario lifecycle and resource limits | Harshita |
| P05 | Separate the product adapter from the benchmark server | Harshita |
| P06 | Coordinate implementation through stable contracts | Harshita |
| P07 | Extend impact indicators only when they add supported value | Harshita |

## Ownership of PRD sections without feature IDs

| PRD sections | Accountable owner and implementation responsibility |
| --- | --- |
| 1–2 eligibility, judging and submission | You own repository provenance ledger, deadline and final package; Vicky supplies training provenance and evidence |
| 3–5 data, engine and shocks | Vicky owns scientific implementation; you own tensor editor and HTTP integration only |
| 6–8 API, UI and impact | You own implementation; Vicky supplies inference and science review |
| 9–10 evidence and prohibited patterns | Vicky owns scientific evidence; you own final compliance audit and removal of prohibited platform behavior |
| 11 organizer questions | You maintain `docs/product/decisions.md`; Vicky supplies technical questions |
| 12 delivery sequence | You own release checklist and handoff tracking |
| 13 research sources | Vicky maintains scientific attribution and method notes; you assemble root NOTICE and LICENSE |
| 14 feature index | You maintain completion ledger, including IDs added after the index |
| 15 source precedence | You maintain contract decisions; Vicky verifies scientific source interpretation |
| 16–20 data semantics, assets, exact metrics, shocks | Vicky implements and tests; you consume schemas and fixtures |
| 21 repository scanner | You run and audit exact final tree; Vicky fixes flags in owned imports/artifacts |
| 22 official API | You implement; Vicky supplies engine readiness and deterministic behavior |
| 23 module boundaries | You enforce integration boundaries; Vicky owns scientific subtree |
| 24 acceptance tests | Named T01–T10 owners in matrix; you run final whole-system suite |
| 25 coding LLM instructions | Each implements within owned tree; you enforce final completeness |
| 26 pinned links | Vicky records authoritative source hashes; you include references in submission docs |
| 27 product additions | You implement P01 and P03–P07; Vicky creates P02 fixture, you integrate its UI |
| 28 adapter data models | You implement schemas, runtime models, hashing, upload limits and lifecycle |

