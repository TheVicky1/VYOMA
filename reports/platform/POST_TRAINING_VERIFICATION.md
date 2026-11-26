# Post-training verification and integration reconciliation

Date: 27 November 2026. Pulled baseline: `4349b4d` (platform PR17), following science PR16 `fd7e22e`. Baseline checkout was clean. Verification fixes are local on `codex/post-training-verification`; no new PR, commit, push, merge or submission was performed.

## Outcome

All available local integration gates pass on the merged source plus the fixes described below. Consolidated outcome is `local_acceptance_passed=true`, `final_release_accepted=false`, `status=partial`. The user confirmed the constrained Linux/Docker rehearsal has **not** run. Docker/Podman executables, Docker Desktop binary and Docker socket were not found in the checked local locations. No Linux success is inferred from Windows or macOS evidence.

Current evidence: `reports/platform/post-training-20261127/summary.json`, `SUMMARY.md`, logs, environment, JUnit, screenshots, official-source/scanner/parity records, fresh-export records, handoff and advisory reports, plus `evidence_sha256.json`. Required declared bundle: 192 files, 3,355,809 bytes. The manifest was verified unchanged at the end and again after evidence preservation. This is current working-tree evidence, not certification of a future commit.

## 1. What changed when Vicky finished

The production choice is **RETAIN C3-A**, not promote C6-A. Root manifest selects MonsoonResCNN and model SHA-256 `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`. The completed C6-A checkpoint `f55569a2449dea97bc2cd360967e60b864aace83e7cad2fc82350afa4a918ba0` remains research-only. C5-A is also not production. Production checkpoint, transforms, static fields and scientific implementation were not edited in this verification.

Authoritative decision sources are reports/science/c6a_final_candidate_decision.md and final_model_research_audit.md. The earlier blocker was final candidate selection/review; a genuine trained C3-A had already been serving our application. Completed new training does not imply that the newest checkpoint should replace it.

Recorded comparison on 718 validation windows: C6-A forecast diagnostic points 11.7890 versus C3-A 9.6354, but Bay warm-ocean full pass 617/718 versus 703/718; maximum Bay standardized response approximately 10.99 versus 6.48. That regression is why Vicky retained C3-A. C3-A's Arabian full pass is 55/718, and some longer-lead skill is negative. These limitations remain visible. A report's 718 successful evaluation windows means successful evaluation execution, not 718 passed shock gates. Saved validation results and a selection decision do not guarantee hidden qualification.

Root C3-A validation/shock reports match the production checkpoint and each record val split / 718 succeeded / 0 execution failures. C6-A reports match its separate candidate hash. Selected science decision/research audit/comparison records are now included in the required release inventory for provenance.

## 2. Earlier unfinished work — current disposition

| Earlier unfinished item | Current verification/result | Remaining condition |
| --- | --- | --- |
| H0 producer metadata/transform/interface reconciliation | Root metadata/schema and checkpoint/static/transform hashes pass with current source. | Repeat after any approved artifact/interface change. |
| Final model selection and scientific review | Vicky's committed final comparison/research freeze explicitly retains C3-A. No weight swap needed or performed. | Final release-inventory review/attestation remains separate; scientific weaknesses are not erased. |
| H1 genuine CPU integration | Read-only handoff preflight, genuine 1/10/14 rollout, finite physical output, exact zero shock, nonzero response, immutability and request isolation pass. | Constrained Linux timing/memory is not established by local CPU smoke. |
| Official HTTP/list/base64 contract | All six unchanged official validator cases pass on genuine production C3-A. | Rerun against final released source/artifacts. |
| Exact shock-helper compatibility | Independent pinned-kit differential masks, both intervention tensors, causality flags/metrics/points and strict >10 rain boundary pass. | Does not replay the full validation dataset or certify hidden shocks. |
| Merged client/API compatibility | Genuine direct-engine/product Prime equality, real configured-origin preflight/admission, cross-origin context header continuity, compare/impact/replay and upstream-failure recovery pass. | Trusted LAN transport itself has not been tested here; public hosting remains outside local design. |
| H3 offline climate dashboard | Real Chrome demo, actual fixture-date summary, custom/preset interventions, revision updates, scales/pressure units, replay/imported rerun, readable evidence and invalid-upload/upstream-loss clearing pass. No page errors or external browser requests. | Independent marketing /explorer routing is a separate deployment feature; the verified climate UI is port8080. |
| Cleaned repository/CI lint issue | Root Ruff, diff whitespace and 102 tracked JSON / 18 YAML parses pass. Marketing inventory verifies 90 files and two existing pages. Old unused-import CI warning was resolved in merged cleanup. | Hosted CI status is not inferred; current verification fixes are uncommitted. |
| Missing-file/cache reliance | Fresh declared export passes source-module containment probe and genuine two-process product HTTP without research candidate checkpoints or original-checkout module imports. | This is a fresh filesystem export, not a clean Git clone, no-network sandbox or hardware-constrained run. |
| Dependency compatibility/security snapshot | pip check and runtime snapshot verification pass; refreshed installed-environment advisory scan reports zero known advisories. | Local project lacks a PyPI advisory record; scan is not proof of no application vulnerabilities. Linux wheels/locks still need actual Linux rebuild/acceptance. |
| Two-page brief/evidence-supported claims | Draft regenerated for selected C3-A and committed retain decision, with genuine current screenshots. Exactly two pages, both rendered and visually checked. PDF binary attributes preserve structural xref whitespace. | Final reviewed non-draft submission copy and final release evidence still needed. |
| H4 constrained Linux/offline/readonly rehearsal | Image/harness/runbook exist. User explicitly confirms not run. | Actual four-core/memory-capped/read-only/network-none run, cgroup peak and latency distribution, image ID, package lock/rebuild and inspect evidence. |
| Final legal/data/public/deadline/submission checks | Original-code MIT choice and LICENSE/NOTICE are present. | Confirm third-party/data permissions/notices, public repository, organizer deadline/timezone, final reviewed PDF, clean final source and actual submission confirmation. |

## 3. Merge regression fixed

Product CORS had been changed to advertise wildcard access and accept configurable origins, while API request admission still hardcoded the old local origins. This created inconsistent preflight/readiness behaviour and rejected explicitly configured development frontends.

The corrected implementation shares one explicit origin parser/policy between CORS and API middleware. Defaults remain the two local product origins; actual same-origin requests remain allowed. Wildcards, null origins, userinfo, paths, whitespace and malformed ports are rejected. Only required methods and Content-Type/X-Context-ID headers are advertised. X-Context-ID is explicitly exposed so cross-origin clients can preserve context without relying on cross-site cookies. Credentials remain disabled for cross-origin cookies. A configured origin test covers initialization, cookie-free context access and scenario execution; an untrusted origin is rejected. Genuine two-process HTTP tests also verify this policy and live health detection after upstream termination.

Existing same-origin browser behaviour and engine/official HTTP signatures are preserved. The product adapter continues to use bounded loopback HTTP to one scientific server; it does not load a second model. Historical dashboard --artifacts instructions and the claim that official inference is optional are incorrect for the current code.

## 4. Tooling/documentation corrections

- Added canonical current integration reference: docs/integration/POST_TRAINING_RECONCILIATION.md. Historical frontend/cross-device handoffs are marked obsolete at the top; their provenance is preserved rather than rewriting old observations.
- Added exact official helper differential evidence to the official acceptance stage. The first new parity integration exposed a tool import-path error because evaluation is source-only rather than an installed runtime package. Explicit repository tool import path corrected it; subsequent official stage and final pipeline pass. No science tests were weakened to conceal a skipped case.
- Added fresh-export stage. Initial export probing exposed macOS temporary-directory aliasing against strict symlink checks; canonicalizing the export root corrected the tool path. Content checks still reject actual release symlinks/escaping paths. Fresh-export retest and final pipeline pass.
- Replaced the browser's obsolete hardcoded 'not 2016' check with assertions against actual dates from the bundled fixture.
- Refreshed the two-page brief's stale 'await model promotion/review' language to reflect the committed retain decision while preserving final acceptance limitations.
- Added PDF binary attributes after git's text whitespace checker misclassified structural PDF xref whitespace. Source whitespace remains checked; PDF layout/page count were separately verified.

The first acceptance attempt and targeted retests were not reported as a pass before fixes. The final evidence folder is the completed passing local run.

## 5. Final local test evidence

- pytest: **205 passed, 2 skipped, 22 warnings, 12 subtests passed**. Full transcript and JUnit retain failures/skips/warnings counts explicitly.
- Skips: science tests expecting an external full provided NetCDF and a fixed sibling kit-reference path remain skipped. Independent helper parity now passes using the prepared verified kit, but the skipped original test is not relabelled as passed. The sealed 2020–2021 data was not evaluated.
- Read-only genuine handoff preflight: passed, production C3-A hash unchanged.
- Genuine engine and official/product HTTP, configured-origin context continuity, fresh export and browser: passed.
- Exact official schema validator: six cases passed. Official scanner: **15/15, zero flags**. Helper parity: passed. Full source digests/commit retained.
- Root lint, source whitespace and tracked JSON/YAML parse checks: passed. Runtime dependency snapshot and pip check: passed. Known-advisory scan: zero known entries at scan time; local editable package explicitly skipped by the database audit.
- Full tracked tree observation: 499 tracked files / 175,038,783 bytes; artifact/checkpoint trees 91,563,779 bytes. No tracked file above10 MiB outside those trees was found. Counts describe the pulled tracked tree before committing new verification files, not Git object/history size.
- Existing/new science warnings are retained, not silenced by editing Vicky-owned implementation. They do not turn tests into failures or establish absence of scientific risk.

## 6. Phase status and next actions

There are five shared handoff gates, H0–H4. H0 contracts and H1 local genuine integration are reverified. H2 has completed comparative science and an explicit production freeze, with known limitations; hidden qualification remains unproven. H3 climate application workflow is reverified against the merged engine. H4 is not complete.

Next: Vicky runs the constrained Linux instructions against the same source/artifact snapshot; review any layer-specific failures rather than increasing limits. Final acceptance must later be repeated on the clean frozen release commit. Review the regenerated brief and attribution with the team. Independently decide whether to connect marketing navigation to the climate product; a functioning static landing page is not an integrated explorer. Verify hosted CI/public repository/deadline and obtain explicit final evidence/reviews before submission.

The current no-PR instruction is preserved. No model retraining, C6 promotion, checkpoint editing, Docker success, final release approval or submission is invented.
