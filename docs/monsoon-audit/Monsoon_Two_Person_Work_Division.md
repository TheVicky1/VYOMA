# Monsoon Twin Two Person Implementation Plan

Complete feature allocation and integration contract | 26 November 2026 | Based on PRD version 3

Person A means you. Person B means your friend. This is a default allocation by subsystem, not an assumption about either person’s experience. Person A owns science, the learned engine, official inference API and release engineering. Person B owns the product adapter, scenarios, offline dashboard, impact calculations and product documentation. Every deliverable has exactly one implementation owner. The other person can review and report issues without editing that owner’s files.

Use this plan together with Monsoon_PRD_v3.md. The PRD defines behavior and exact official metrics; this document defines who implements it and how the pieces connect. This plan does not reduce any mandatory requirement. Optional PRD features are allocated too, but remain conditional: an explicit documented deferral is acceptable for P2 features; core requirements cannot be deferred.

## 1 Ownership rules that prevent merge conflicts

Person A is repository maintainer and final merge owner. Create a suitable new hackathon repository, preserve honest event commits and use codex/science-engine for A and codex/product-explorer for B if following the workspace branch convention. Each person works in a separate checkout or worktree on their own branch. Never run concurrent Git operations in a shared working directory. Do not rewrite each other’s branch history.

Directories are exclusive write boundaries. A owns root and shared contracts. B owns product directories and their lockfiles. A must not implement dashboard files; B must not alter model loading or official routes. Cross boundary changes are requested through an issue with exact proposed interface, then implemented by the directory owner. A merge conflict is resolved by the owner of the affected path, not whichever person merges last.

| Exclusive owner | Paths and artifacts |
| --- | --- |
| A | serve.py; inference/**; models/**; data/**; training/**; evaluation/**; contracts/**; artifacts/**; checkpoints/**; configs/science/**; tests/science/**; tests/contract/**; scripts/science/**; tooling/official-kit/** |
| A | README.md; requirements.txt; requirements-training.txt; root pyproject.toml if used; .gitignore; .gitattributes; .github/**; LICENSE; NOTICE; scripts/release/**; tests/release/**; docs/integration/**; docs/release/**; submission/** |
| B | product_api/**; scenarios/**; impacts/**; dashboard/** including package.json and frontend lockfile; assets/product/**; configs/product/**; tests/product/**; tests/dashboard/**; scripts/product/**; docs/product/**; requirements-product.txt; product artifact and scenario schemas inside product_api/schemas/** |

No generic shared src/utils.py or shared tests/test_everything.py. Put pure engine helpers under inference and product helpers under product_api. A owns official grid/units schema; B reads it through metadata or a committed schema file. A owns the final runtime checkpoint and static artifacts. B never changes weights or copies a different model into product folders.

Root README integration: B writes docs/product/README_PRODUCT.md with product setup and demo steps. A links it from root README. B supplies dependency changes in requirements-product.txt; A validates root installation instructions and release bundle. Only A edits root CI; B provides product check commands and fixtures. Neither checks large data, build caches, node_modules or /tmp outputs into source.

## 2 First integration contract before feature development

A delivers the authoritative contract in the first work block. B reviews it immediately and can build the interface against explicit development fixtures while A trains. No learned model is needed to freeze tensor shapes, units, official routes and metadata. No development mock is allowed in production or submission inference.

| Contract deliverable | Owner | Consumer and acceptance |
| --- | --- | --- |
| contracts/official_api.json | A | B reads exact health/simulate schema; official routes unchanged |
| contracts/grid.json | A | B uses 32 south to north rows,36 west to east columns,channel names and physical units |
| contracts/artifact_manifest.schema.json | A | A engine validates model/static/transform hashes; B reads identifiers |
| contracts/product_metadata.schema.json | A | B consumes versioned engine metadata through product adapter |
| product_api/schemas/** | B | A reviews compatibility; B owns BaseContext ScenarioConfig ScenarioRun and errors |
| contracts/examples/** | A | Synthetic request fixtures marked DEVELOPMENT ONLY; no fake skill or fake forecast claims |
| docs/integration/CONTRACT_CHANGELOG.md | A | A records agreed compatible changes before either implementation depends on them |

Official server: A implements POST /health and POST /simulate on port 8000, with canonical physical nested lists and tolerated base64 input. B must call this service rather than importing the engine into the product adapter. This single path guarantees live dashboard coupling and avoids duplicate model memory. Official endpoints require no product IDs, login, date or API key.

Engine metadata: A provides a read only internal metadata export generated from artifacts, or optional GET /metadata returning schema_version, model_name, model_hash, transform_version, grid_hash, channel names and units, max_steps=14 and static artifact hash. This additional route must not alter official routes or add plotting imports. B adapter exposes GET /api/metadata after verifying compatibility. If metadata is not ready, show unavailable rather than inventing a version.

Runtime topology: official inference server port 8000; B product adapter port 8001 by default; browser talks to B adapter through same origin or a development proxy. B adapter forwards simulations to the configured local engine URL only and returns the raw outputs plus product metadata in a separate product response. Grader launches only python serve.py --port 8000 and does not need the product process. Dashboard demo launches both. This resolves PRD ambiguity between shared in process wrapper and HTTP coupling: HTTP is the chosen implementation.

BaseContext includes schema_version, grid_hash, input_history_hash, phase, steps, model_hash, transform_version, provenance and optional observed_dates. ScenarioConfig includes ID name base_context_hash revision physical delta and hash plus optional geometry. ScenarioRun includes run_id scenario revision status output timing hashes and error. Product serialization rules and schema are B owned; A reviews physical semantics. Product timestamps are never used to retrieve weather.

Use SHA256 over a canonical byte representation: arrays converted to contiguous little endian float32 with explicit shape/channel/grid metadata; encode phase consistently; stable sorted JSON for scalar configuration. Record the hashing version. B owns product hashes, A owns artifact file hashes. Round trip serialization must preserve hash semantics. Hash equality alone is not validation of units or coordinates.

## 3 Complete PRD feature ownership matrix

| ID | Feature | Owner | Handoff or boundary |
| --- | --- | --- | --- |
| G01 | Build original work during the hackathon | A | A creates event repository; B records authorship in B paths. |
| G02 | Establish the authoritative kit | A | A pins kit and verifies assets; B consumes frozen contract. |
| G03 | Package the complete submission | A | A assembles final submission; B supplies product bundle and manifest. |
| G04 | Document design and failure modes | A | A owns final PDF/page one; B authors page two and screenshots. |
| D01 | Audit the provided data | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D02 | Preserve grid and channel alignment | A | A owns scientific alignment tests; B owns north up rendering tests. |
| D03 | Use leakage free chronological splits | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D04 | Create consecutive daily windows | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D05 | Keep transformations reversible | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D06 | Handle missingness explicitly | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D07 | Condition on geography and season | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| D08 | Balance rare and ordinary weather | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M01 | Build a genuine learned transition model | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M02 | Perform free running rollouts | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M03 | Train for compounding error | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M04 | Treat rainfall separately where useful | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M05 | Prevent collapse into smooth averages | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M06 | Keep trajectories physically bounded | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M07 | Model cross variable relationships | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M08 | Use an architecture suited to CPU limits | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| M09 | Make physics claims defensible | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| S01 | Apply the initial intervention correctly | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| S02 | Guarantee zero shock equivalence | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| S03 | Accept arbitrary valid shocks | A | A accepts arbitrary tensors; B implements editor construction. |
| S04 | Measure initial locality and evolving propagation | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| S05 | Test sensitivity and out of distribution shocks | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| S06 | Describe counterfactual limits honestly | A | A approves scientific wording; B displays approved limits. |
| A01 | Match the official HTTP contract | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| A02 | Start offline and load once | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| A03 | Meet the complete request deadline | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| A04 | Run from a read only repository | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| A05 | Isolate requests and validate inputs | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| A06 | Report timing and failures honestly | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U01 | Drive the dashboard from the real simulator | B | B must use A official simulate endpoint; no independent forecast code. |
| U02 | Compare both worlds at the same time | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U03 | Provide a usable intervention editor | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U04 | Expose all six weather layers | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U05 | Work completely offline | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U06 | Respect the actual spatial resolution | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U07 | Export reproducible scenarios | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| U08 | Add uncertainty only with evidence | A | A owns optional ensemble/calibration and decision; B only displays approved outputs. |
| I01 | Deliver one complete rainfall impact workflow | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| I02 | Keep impact claims within available data | B | B documents metric assumptions; A reviews scientific claims. |
| I03 | Use optional soil water proxies transparently | B | B optional bucket proxy with explicit parameters; A reviews claim scope. |
| V01 | Build a trustworthy local benchmark | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| V02 | Keep evidence for architectural additions | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T01 | Validate the complete array path | A | A owns disk through API test; B supplies API through map evidence. |
| T02 | Verify all horizon boundaries | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T03 | Test exact official shocks | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T04 | Verify score boundaries | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T05 | Prove real zero shock equality | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T06 | Test real propagation without artifacts | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T07 | Rehearse final runtime | A | A tests official sandbox; B supplies offline full product rehearsal. |
| T08 | Test live UI failure and provenance | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T09 | Check data partition integrity | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| T10 | Audit packaging and scanner behavior | A | Implement and test in exclusive owned paths; provide evidence against final commit. |
| P01 | Provide a validated input initialization workflow | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| P02 | Include a minimal demonstration input | B | B packages three input days; A supplies verified provenance and data extraction. |
| P03 | Manage independent alternate scenarios | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| P04 | Define scenario lifecycle and resource limits | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| P05 | Separate the product adapter from the benchmark server | B | Implement and test in exclusive owned paths; provide evidence against final commit. |
| P06 | Coordinate implementation through stable contracts | B | B maintains product integration tracker; A owns shared contract and root CI. |
| P07 | Extend impact indicators only when they add supported value | B | Implement and test in exclusive owned paths; provide evidence against final commit. |

All 63 PRD feature and test IDs are allocated above. U08 belongs to A because calibrated uncertainty is a modelling deliverable; B implements display only after A supplies an approved schema. Contributions in the final column do not create joint file ownership. A feature owner is responsible for assembling all evidence, including evidence supplied by the other person.

## 4 Person A detailed implementation packages

### A01 Repository official sources and shared contracts

Give both workstreams a stable foundation and an authoritative set of formats.

Implementation tasks: Create repository during event; read local instructions; preserve licenses and ERA5 notice; pin kit commit and release; download outside submission tree; verify published digests; inventory Python dependencies; create contracts and CI skeleton; track organizer questions with conservative defaults.

Deliverables: Root setup docs, contracts, source manifest, license notices, kit tooling and root CI.

Done when: B can parse contract fixtures and develop without guessing channel order units coordinates or response shape. No raw weather archive committed.

Dependencies and handoff: No external blocker except official assets; publish contract before A02 and B implementation. A owns all later contract edits.

### A02 Data audit and sample construction

Make sure the model trains on the correct days and measurements.

Implementation tasks: Validate data/static schema and 6209 dates; inspect missingness extrema and stats; check coordinate orientation; split chronologically before windows; fit training only transforms; implement reversible transforms and phase encoding; persist split manifest; generate B requested three day demo input provenance; keep data acquisition outside inference.

Deliverables: Audit report, dataset loader, window builder, split manifests, transform configuration and approved sample input for B.

Done when: D01–D08 and T09 tests pass; no leakage; all physical units and rain aggregation verified. Sample is inputs only and from permitted training years.

Dependencies and handoff: Uses A01; B can start synthetic UI before sample delivery. A02 does not wait for dashboard.

### A03 Model and training experiments

Train the actual weather transition that both the grader and UI will use.

Implementation tasks: Implement compact residual CNN with shared six variable representation geography phase; rain nonnegative head; test one day training; introduce multi step curriculum; evaluate state rain structure losses and rare event sampling; record seeds configurations and checkpoints; tune local support versus spatial context; run controlled ablations.

Deliverables: models and training modules, real checkpoint, reproducibility commands, training logs and experiment results.

Done when: Genuine trained weights load; recursive held out metrics exist at leads1 4 8; no fabricated skill; all channels evaluated. Do not declare success based on one day training loss.

Dependencies and handoff: Uses A02. Publish small real learned candidate early for B; improved checkpoints retain manifest compatibility or agreed version bump.

### A04 Official CPU inference service

Provide the single weather engine used everywhere.

Implementation tasks: Implement validated list/base64 decoder, phase advancement, one time physical perturbation, isolated history rollout, inverse transforms, finite shape bounds checks, load once startup warmup and readiness. Return exact official fields; handle horizons1–14; reject malformed requests; enforce read only runtime and /tmp caches; publish metadata.

Deliverables: serve.py, inference modules, artifact manifest and contract tests.

Done when: Official validator passes all six cases; direct1/14 tests pass; zero shock exact; A B A request isolation; no redirects; missing artifact fails startup; healthy ready only after warmup.

Dependencies and handoff: Can develop against shape fixtures while A03 trains, but final service must load real checkpoint. B uses this HTTP endpoint only.

### A05 Benchmark shock verification and model improvements

Prove performance and diagnose why the model succeeds or fails.

Implementation tasks: Use pinned official scoring functions; construct persistence and training derived climatology; report physical/weighted errors CSI and scores; test exact shock masks magnitudes null locality energy growth no teleport stability; inspect anti blur each channel/window; investigate failure regimes; keep hidden orchestration assumptions explicit.

Deliverables: evaluation modules, reproducible benchmark configuration, raw metrics, plots and failure report.

Done when: T03–T06 and T09 pass; real held out evidence supports day four qualification target. No claim of guaranteed hidden score. Both official shocks tested over multiple held out windows.

Dependencies and handoff: Uses A03/A04. Deliver compact evaluation JSON and chart assets to B for observatory. B must distinguish static validation evidence from current simulation diagnostics.

### A06 CPU performance deployment and final artifacts

Make the server reliable in the actual evaluation environment.

Implementation tasks: Profile full HTTP runtime and serialization; bound threads; benchmark memory/latency; optionally compare ONNX only if useful; check read only no network and no cache launch; run official scan unchanged; inspect inference closure and all flags; resolve LFS objects; keep full multi year data outside repository; produce final artifact hashes and release manifest.

Deliverables: CPU benchmark report, isolated runtime test, scan JSON, final checkpoint/static/stats and root deployment scripts.

Done when: Each ten day call<5 seconds with margin on tested comparable hardware; startup<120 seconds; six GB/four cores/CPU budget; response<80MiB; no forbidden runtime imports; complete local assets.

Dependencies and handoff: A owns official process and release CI. B supplies frontend build/product requirements separately. Product load tests must not run during official benchmark measurements.

### A07 Scientific claims optional uncertainty and submission

Own the final scientific and submission decision.

Implementation tasks: Review all physical and impact language; allocate optional calibrated ensemble experiments only after P0; write brief page one; assemble two page PDF from B page two content; maintain root README; freeze final checkpoint and commit; verify public repository and accessible artifacts; submit repo and PDF through organizer procedure.

Deliverables: Final brief PDF, final README, evidence index, release checklist and submission receipt.

Done when: All mandatory gates documented; optional items either implemented and tested or explicitly deferred. Final PDF<=2 pages. Actual submission owner and deadline recorded; no post deadline fixes assumed.

Dependencies and handoff: Requires B final bundle and page two content. If external submission UI or deadline details are unavailable, A obtains them and records submission pending rather than claiming done.

## 5 Person B detailed implementation packages

### B01 Product schemas adapter and development harness

Create the bridge between user actions and the official simulation service.

Implementation tasks: Build separate product API on8001; implement versioned BaseContext ScenarioConfig ScenarioRun and errors; load A metadata; forward physical simulate requests unchanged; no direct model import; define stable JSON response wrappers; add local frontend proxy; create clearly marked development mock outside production path.

Deliverables: product_api modules/schemas, product requirements, product README and development fixture harness.

Done when: UI can connect against mock while A trains; same integration suite passes against real server later; production refuses mocks; official endpoint independent of product process.

Dependencies and handoff: Depends only A01 contracts. Request shared schema changes through A. B owns only product schema paths.

### B02 Initialization upload and demo workflow

Give judges a safe way to start with three real observed days.

Implementation tasks: Support canonical JSON history plus phase; add compatible NetCDF product adapter if supported dependencies are available; validate units channel order coordinates finite values exact shape and date continuity; bound file size before parsing; no silent regrid; package A supplied three day sample in assets/product; preview selection before run.

Deliverables: Input form, parsing validation, demo asset/provenance, error messages and upload tests.

Done when: Malformed shifted grid missing channel and nonfinite fixtures fail clearly; demo invokes fresh model; no archived forecasts. NetCDF parser capability documented; mandatory canonical input workflow works without extra runtime downloads.

Dependencies and handoff: A supplies scientific schema/demo extraction. A must not own B uploads code or copy product fixtures into inference artifacts.

### B03 Scenario manager and intervention editor

Let users create independent alternate worlds without corrupting the baseline.

Implementation tasks: Implement immutable context, revisions and canonical hashes; Prime plus up to three initial branches; named branch create/edit/delete/reset; region and channel selection; physical amplitudes and smooth boundaries; official warm/stall presets; preview actual delta; exact percent wind conversion; bounded queue states; stale response protection; cancellation semantics.

Deliverables: scenarios modules, editor UI, lifecycle tests and branch comparison data.

Done when: No chained states; no cross mutation; edits invalidate old outputs; context mismatch blocks comparison; late response cannot overwrite latest; preset tensor parity with A fixtures.

Dependencies and handoff: Uses B01 and A grid/mask fixtures. B constructs delta; A engine applies it once. Do not apply delta to history in B and also send delta to A.

### B04 Offline map forecast and comparison interface

Make the actual forecasts understandable and inspectable.

Implementation tasks: Implement six layers, wind vectors, input view, synchronized1–14 timeline, Prime/branch/difference panels, fixed paired scales and zero centred differences, correct north up map, cell tooltip, regional selection, Celsius/hPa display conversion only, loading/error/stale status and model provenance. Bundle all maps fonts scripts icons.

Deliverables: dashboard source/build, local assets and UI integration tests.

Done when: Displayed values match API; no normalized outputs; no external tile/CDN requirements; all controls work offline; sample and arbitrary new shock run live; failure does not show stale success.

Dependencies and handoff: Develop against A fixtures then real A04 endpoint. B owns package lockfile and frontend dependency bundle. Dashboard never computes a separate weather trajectory.

### B05 Rainfall impact and regional aggregation

Translate simulated fields into transparent regional indicators.

Implementation tasks: Implement cosine latitude/intersection area weighting or disclosed centre inclusion; daily means accumulation branch difference heavy/low rain days grid fractions temperature exposure; units and configurable thresholds; strict>10 benchmark layer separate from impact settings; longest wet/dry optional; no unverified flood probabilities crop loss or official warning claims.

Deliverables: impacts modules, formula/assumption register, rainfall explorer and unit tests.

Done when: Pure output derived calculations; known arrays yield exact totals/means; ocean/land selection explicit; empty region errors clear; consecutive sequences reset correctly. A approves scientific wording before final display.

Dependencies and handoff: Uses B03/B04 raw outputs and region masks. Soil bucket is B owned P2 and requires initial storage capacity ET/drainage assumptions and sensitivity before shipping.

### B06 Observatory diagnostics exports and replay

Expose evidence and let another user reproduce an experiment.

Implementation tasks: Display A benchmark JSON as historical validation with split/lead/sample metadata; compute current branch sensitivity using approved exact formulas or A metric artifacts without importing data acquisition; show timing/version/limits; implement export/import of full inputs delta phase hashes raw outputs and replay; compare contexts before delta charts.

Deliverables: Observatory, scenario export schema/replay code, diagnostics parity tests and limitations copy.

Done when: No live RMSE without truth; no fake accuracy or uncertainty; exported scenario replay deterministic; model mismatch explicit. Numerical diagnostics match A provided fixtures; no stale validation linked to new checkpoint.

Dependencies and handoff: A supplies official numerical fixtures/validation evidence. B owns live presentation/product diagnostics; A retains evaluation metric authority.

### B07 Product tests documentation and demo handoff

Deliver a complete offline product that A can package without editing your files.

Implementation tasks: Run full product offline fresh cache rehearsal; bounded multi branch memory; upload/lifecycle/plot/impact/replay tests; provide startup commands and requirements; write docs/product guides and demo script; create brief page two content and current screenshots; package built frontend and product manifest; check all root links with A.

Deliverables: Product evidence, bundle manifest, docs, brief page two source and reproducible demo instructions.

Done when: T08 and all B owned P0 pass against real final checkpoint; no mocks; no remote assets; startup/run error states explicit; A can execute documented commands without undocumented local state.

Dependencies and handoff: A07 integrates only final PDF/root README/release files. B fixes any failures inside B paths during freeze rehearsal.

## 6 Integration fixtures and expected handoffs

| Handoff | Producer | Required content | Consumer test |
| --- | --- | --- | --- |
| H1 frozen interface | A | grid units official schemas synthetic fixtures | B validates frontend decoder before model training |
| H2 approved sample | A | three days phase provenance hash | B demo loads and sends exact inputs |
| H3 first learned server | A | real small checkpoint serve command metadata | B replaces mock and compares sample requests |
| H4 product workflow | B | adapter UI delta editor rainfall tests | A verifies no official contract interference |
| H5 evaluation evidence | A | checkpoint keyed metrics exact shock fixtures | B observatory shows matching checkpoint and parity |
| H6 final product bundle | B | offline build dependencies tests docs brief page two | A clean room launch and release scan |
| H7 final freeze | A | checkpoint hashes final commit brief release manifest | B reruns live workflow against frozen engine |

Each handoff includes commit, artifact hashes, exact commands, expected outputs and known failures. Receiver acknowledges compatible or files a specific issue. A file being present is not proof of compatibility. No checkpoint replacement after H7 without rerunning model API product and release gates.

## 7 Dependency based schedule for parallel work

| Milestone | A work | B work | Gate to next milestone |
| --- | --- | --- | --- |
| 0 interface freeze | A01 contracts root setup | B01 schemas mock harness and UI skeleton | H1 agreed |
| 1 data and scaffold | A02 data; A04 service skeleton; A03 one day training | B02 input; B03 scenario state; B04 map with explicit fixtures | H2 sample and initial schema checks |
| 2 first real integration | A03 real small candidate; A04 validated CPU server | Replace mock; end to end Prime branch maps; B05 rainfall | H3 real model live path |
| 3 scientific improvement | A05 rollout rain blur shocks; A06 profiling | B03 lifecycle; B04 polish; B05 impact; B06 export observatory | H4/H5 numerical and workflow parity |
| 4 release candidate | A06 isolated checks scan; A07 page one and manifest | B07 full offline bundle docs page two final screenshots | H6 clean machine rehearsal |
| 5 submission freeze | A final PDF commit submission record | B final live demo and product checks on frozen model | H7 all mandatory gates passed |

No fixed duration is assumed because event deadline and available compute are not supplied. A maintains actual deadline and milestone times in docs/integration/SCHEDULE.md. Reserve a final integration block before the deadline; do not spend the entire event on training. B can progress independently on fixtures through milestone1, but cannot declare a live feature complete before H3.

## 8 Ownership of tests and cross subsystem defects

A owns T01 end to end tensor evidence and receives B screenshot/tooltip assertions; A owns T02–T07 T09 T10. B owns T08 and product lifecycle/upload/replay tests. Test ownership does not permit edits across path boundaries. A tests use tests/science tests/contract tests/release; B tests use tests/product tests/dashboard. Store common immutable fixtures under contracts/examples with A as sole writer.

When a mismatch appears, capture original request bytes, expected physical values, actual response, checkpoint and revisions. Route wrong model units/channel/order/phase/rollout to A. Route wrong preview/display/region weighting/upload/lifecycle/impact to B. Route schema mismatch to A for shared contract or B for product schema. The receiving owner investigates first; no silent compensating conversion in the other subsystem.

No product queue delays during official benchmark tests. B serializes interactive engine work by default and disables product activity for A release benchmarks. For a combined demo, A and B profile actual latency under chosen concurrency. Do not add retries that create duplicate jobs; failed official requests are not retried by the grader. Product retries require explicit user action or idempotent run IDs.

## 9 Optional scope is assigned and controlled

| Optional scope | Implementation owner | Prerequisite and decision |
| --- | --- | --- |
| Ensemble uncertainty U08 | A science; B display only | A demonstrates calibration and runtime; otherwise defer explicitly |
| Soil water proxy I03 | B | Core rainfall complete; assumptions tests and A science review |
| Wet dry consecutive indicators P07 | B | Core impact and region semantics pass |
| Flood and agriculture themed views | B | Reuse valid indicators; no unsupported outcome claims |
| Multiple branches P03 | B | Single branch official shocks and core UI reliable |
| ONNX/operator/multiscale candidate | A | Measured improvement against baseline and CPU/shock tests |
| Marketing landing page | B if any time remains | Outside core PRD; no delay to qualification or submission |

Optional feature ownership is not an instruction to build every experiment. A records final include/defer decision in the release checklist after consulting B. A mandatory extension cannot be deferred; optional soil proxy and marketing can. No optional model change may bypass final regression tests.

## 10 Documentation submission and final accountability

| Deliverable | Owner | Contributor |
| --- | --- | --- |
| Root README setup training evaluation serving | A | B product guide and startup steps |
| Product guide and live demo script | B | A scientific failure limits and model explanations |
| Data and training reproducibility | A | B links from observatory |
| Impact formulas assumptions UI help | B | A scientific review |
| Two page brief final PDF | A | B authors page two screenshot and impact story |
| Dependency licenses and source notices | A | B frontend dependency license inventory |
| Final public repository weights/static bundle | A | B product manifest and built assets |
| Final submission action and receipt | A | B checks links and exact frozen demo |
| Live presentation product walkthrough | B | A answers model/science and benchmark questions |
| Final release issue tracking | A | B owns remediation in product paths |

Final go/no go owner is A. B signs product readiness with evidence and open issues. A signs science and deployment readiness. One person must not mark the other’s failed feature passed. If a mandatory failure remains, record it honestly and fix in owner paths; do not call the product complete. Submission completion requires the actual organizer submission action, not merely a commit.

## 11 Merge protocol and change control

Merge small coherent feature branches at each handoff. Author opens a PR with feature IDs, owned paths, commands/tests, artifact changes and known issues. Other person reviews; A merges after required checks. A first merges contract changes, then consumers rebase or merge main into their own branches. Only the feature owner resolves content conflicts in owned files. Avoid wholesale reformatting or renaming unrelated files during the hackathon.

Shared contract changes include schema version, channel order, units, coordinates, transform behavior, phase semantics, artifact paths or model metadata. Proposer provides migration and fixture impact. A implements approved shared changes and publishes H1 delta; B updates only B paths. Official endpoint contract cannot be changed for product convenience.

For binary artifacts A updates checkpoint and manifest atomically in one reviewed change. B records model hash in product test evidence but never copies weights into a second runtime. Git LFS downloads must be resolved before release rehearsal. Source, local artifacts and product build must correspond to the same release commit.

## 12 Completion and allocation checklist

A checklist: G01–G04; D01–D08; M01–M09; S01–S06; A01–A06; U08 optional; V01–V02; T01–T07 T09 T10. B checklist: U01–U07; I01–I03 including optional proxy; T08; P01–P07. This is all63 PRD IDs. Non feature sections are covered by ownership below.

| PRD sections without standalone IDs | Accountable owner |
| --- | --- |
| 10 prohibited patterns;11 organizer decisions;12 go/no go | A; B verifies prohibited patterns within B code |
| 13 research;15 source precedence;16 data semantics;17 release assets | A |
| 18 forecast score;19 validity/blur;20 shocks;21 scanner;22 official API | A |
| 23 modules | A owns engine boundaries; B owns adapter/scenarios/impacts boundaries |
| 24 build stages;25 implementation LLM instructions;26 pinned sources | A maintains integration schedule and source authority |
| 27 product additions;28 product data models | B; shared official metadata schema changes owned by A |

Before work begins both people read shared sections1–3 and6–12 plus their own implementation packages. Each coding LLM gets PRD v3, this allocation document and an explicit exclusive path list. Instruct the LLM to report cross boundary needs instead of editing the other owner’s files. A owns final integration but B remains responsible for all B implementation; integration ownership does not transfer unfinished product work to A.
