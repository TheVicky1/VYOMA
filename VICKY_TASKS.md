# Vicky work assignment

> Repository: https://github.com/TheVicky1/DevForge
> Assigned implementation owner: **Vicky**
> Read this file and `docs/monsoon-audit/Monsoon_PRD_v3.md`, then begin the ordered tasks below. This file is an instruction to implement your assigned scope, not merely propose a plan.

## First message to your coding LLM

```text
You are implementing Monsoon Twin in TheVicky1/DevForge as Vicky's coding agent.
Read VICKY_TASKS.md, docs/monsoon-audit/Monsoon_PRD_v3.md and docs/CONTRIBUTING.md.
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


You own the scientific engine from source data to a trained, evaluated CPU model. Your teammate owns HTTP transport, scenarios, dashboard, impact implementation and release assembly. Deliver a callable engine and real artifacts early; do not wait for the complete UI to train.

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

### V1 Audit sources and prepare training data

Make sure the model learns from the correct fields without leakage.

**Files you own:** `data_tools/**`, `configs/ml/data.yaml`, `scripts/science/audit_data.py`, `docs/science/sources.md`, `reports/science/data_audit.json`

**Implementation checklist**

- Pin official kit commit and release; record contract and asset checksums and original notices. Download raw training data outside final repository. Never fetch hidden 2023–24 weather.
- Open delivered NetCDF; verify data/static dimensions, six channels, 6209 expected contiguous dates, exact coordinates and south-to-north order, finite values and physical units. Audit actual release stats; do not invent their numbers.
- Preserve fractional land mask and metres orography. Do not regrid or convert delivered rainfall again. Document source aggregation, ARCO/WB2 difference and leap/phase conventions.
- Build chronological split manifests and full-window exclusion logic. Initial split 2005–17 / 2018–19 / 2020–21. Fit extra transform parameters and sampling thresholds only on training partition. Record supplied all-year statistics separately from split-fitted transforms.
- Implement missingness audit, strict date continuity, leakage assertions and optional justified masked loss handling. Produce marker-cell/axis fixtures for teammate without shipping a historical archive.

**Done when:** Data hashes, schema, orientation, partitions and transform-fit scope have automated assertions; report missing/excluded records.

**Handoff:** Send source manifest, schema review and small coordinate fixture at H0; no UI code.

### V2 Build model and training pipeline

Train a compact model that predicts all six fields together.

**Files you own:** `models/**`, `training/**`, `configs/ml/**`, `requirements/science.txt`, `tests/science/**`

**Implementation checklist**

- Implement compact residual CNN with history encoder, static geography, seasonal phase, shared features and output heads. Explicitly record residual-versus-state choice and boundary padding. No unjustified periodic India boundaries.
- Implement forward/inverse transforms in inference/transforms.py and use exactly the same functions during training. For log rain, apply log in physical nonnegative space and use compatible statistics; never log arbitrary standardized negative values.
- Implement nonnegative precipitation parameterization, tcwv safeguard, bounded valid temperature design and monitoring without silent NaN repair. Preserve meaningful extremes; disclose constraints and activation rates.
- Run a genuine minimal training checkpoint early for H1, then one-step to recursive curriculum 1/2/4/8/10. Select checkpoints by later-year skill, heavy rain, blur, stability and speed.
- Implement state, physical rainfall, optional log rain, structure and rollout losses with documented weights. Compare extreme sampling rather than assume it helps. Keep training reproducible with seeds, config, code ref and resumable checkpoints outside final bundle.
- Ablate geography, season, rollout training, rain treatment, structure loss and candidate architecture additions. Retain evidence of regressions; avoid noise sharpening and invented intervention targets.

**Done when:** Real checkpoint exists, training reproduces, recursive lead metrics measured, all channels output physical states and no fabricated results.

**Handoff:** Deliver first small checkpoint/config and training notes at H1; provide final architecture/ablation rationale at H4.

### V3 Implement deterministic scientific inference

Give the server one tested function that performs the entire physical simulation.

**Files you own:** `inference/engine.py`, `inference/rollout.py`, `inference/transforms.py`, `inference/validation.py`, `requirements/engine.txt`

**Implementation checklist**

- Implement load_engine, metadata and rollout exactly to frozen interface. Load/verify manifest, checkpoint, static fields and transforms once; CPU eval/inference mode; no download/training/UI imports.
- Apply caller delta only once to copied physical final input state. Maintain three-day sliding history, source phase recurrence and physical inverse transforms at each step. Support 1–14 external horizons.
- Test deterministic null versus zero behavior and request order independence; never retain mutable history across requests. Inputs remain unchanged.
- Profile engine-only CPU latency and memory; optimize actual bottlenecks. ONNX/quantization only as measured optional alternatives with scientific parity evidence. Teammate owns full HTTP benchmark.
- Provide internal 15/30-day stress entrypoint in science tooling, not by weakening official API horizon policy. Report stability separately from forecast skill.
- Explain input errors and missing/mismatched artifacts using typed failures teammate can map to HTTP errors. Do not repair invalid outputs silently or fall back to persistence.

**Done when:** Engine runs genuine ten-day trajectories offline and deterministic tests pass; no server implementation required.

**Handoff:** H1 callable engine plus artifacts; H2 engine profile, null results and typed error contract.

### V4 Create the scientific evaluation and shock evidence

Measure whether forecasts and intervention responses actually meet the benchmark.

**Files you own:** `evaluation/**`, `tests/science/**`, `reports/science/**`, `scripts/science/**`

**Implementation checklist**

- Use pinned unchanged public scoring functions in development evaluation environment. Implement evaluation orchestration transparently without claiming hidden outer aggregation is known.
- Build persistence and training-derived 366-slot smoothed seasonal climatology baselines; keep actual dates in evaluation only. Evaluate all six channels/all cells at leads 1/4/8; report physical RMSE, skills and per-window failures.
- Calculate strict >10 rain CSI and hits/misses/false alarms; handle undefined CSI/zero denominator as null with reason. Reproduce latitude-weighted error and exact score saturation helpers.
- Measure day-eight variance ratios, partial credit behavior and structure/spectra where useful. Report individual regimes and anti-blur aggregate; no synthetic sharpness.
- Construct official Bay/Arabian/null tensors and conformance fixtures. Exact masks include 144/120 cells; weaken signed winds via -0.4 component delta. Test local application and arbitrary new-box sensitivity.
- Run exact causality metrics: normalized energy, Manhattan near dilation, 60% day-one localization, late outward growth, teleport fraction, five-std response stability, zero-shock tolerance and point dependency rules.
- Own T03 T04 T06 T09 science tests. Include rain/temperature boundaries, null/variance boundary values, leakage and representative weather regimes. Supply tests/fixtures for teammate’s T01 T05 HTTP checks.
- Publish summary.json per contract with checkpoint/split/data identity and raw values; explain hidden gate uncertainty and failed regimes. Supply diagnostic reference calculations for product, not an imported plotting/evaluation stack in serve.

**Done when:** Metrics reproduce helpers on synthetic cases, real held-out report is complete, no invalid windows quietly dropped and scientific failures are visible.

**Handoff:** H2 machine-readable evidence and preset fixtures; H3 final summary for observatory; fixes for model-caused score failures remain yours.

### V5 Deliver artifacts demo input and scientific documentation

The final submission needs usable local weights and evidence of their origin.

**Files you own:** `artifacts/**`, `checkpoints/**`, `demo_inputs/**`, `docs/science/**`

**Implementation checklist**

- Author the one model manifest and exact hashes for checkpoint/static/transforms; bundle only runtime-required small arrays. Keep training archive, redundant checkpoints and large intermediates outside submission.
- Create one allowed training-year three-day demo fixture with phase/provenance and no future targets or forecast output; verify it does not create archive scanner concerns. Teammate wires loading UI.
- Document training/evaluation commands, compute, limitations, physical assumptions and failure modes. Preserve attribution for official code/data and libraries; send license/NOTICE content to teammate.
- Write page-one brief source text and measured tables in docs/science/brief_page1.md. Teammate owns layout/PDF. Review all final scientific claims and screenshot labels.
- Own optional U08 uncertainty methodology and validation. If implemented, expose deterministic official path separately and calibrated or explicitly uncalibrated product ensemble outputs; teammate displays them only after interface agreement.
- Fix scanner issues in your import closure and artifacts when teammate reports them. Freeze final checkpoint at H4; retraining afterward requires full new evidence and release rerun.

**Done when:** Artifact bundle loads in a fresh CPU process, hashes match report, no unresolved LFS pointers, methods reproducible and page-one claims supported.

**Handoff:** H3 demo + promoted model + metadata; H4 immutable artifact inventory, scientific brief content and signoff.

## Your boundaries and failure routing

Do not edit serve.py, dashboard, product_api, scenarios, impacts, root requirements, CI or README. If transport fails, send the smallest engine-side reproducer to your teammate. If the model is too slow, unstable, blurry, insensitive or inaccurate, own the scientific fix; do not ask frontend to conceal it. Review impact scientific assumptions, but teammate owns implementation and unit tests.

## Your start order

1. Review H0 contracts and official source interpretations with teammate.
2. Complete data audit and a minimal real model, engine and artifacts for H1.
3. Continue rollout/rain/structure training while teammate builds live product.
4. Produce exact evaluation and shock reports, optimize CPU engine, deliver frozen artifacts.
5. Review integration evidence and scientific brief; record optional deferrals explicitly.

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

