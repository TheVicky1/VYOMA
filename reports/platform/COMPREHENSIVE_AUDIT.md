# Comprehensive current implementation audit

26 November2026. Repository base f5323ac plus visible uncommitted platform changes; separate untracked vyoma-frontend inspected read-only. Audit covers source, targeted adversarial probes, automated tests, genuine two-service HTTP, unchanged official tools and installed-package advisories. No application fixes made during this audit. No assertion of vulnerability absence or hidden leaderboard qualification.

## Verdict

Scientific inference and hardened API are real and locally functional. The product is NOT end-to-end complete or release ready. Legacy dashboard integration, impact arithmetic, scientific-report schema, final packaging and environment verification have unresolved issues. Separate marketing frontend is not the climate dashboard. Prior claims that all application work is complete would be incorrect.

## Verified evidence

-77 tests pass for platform plus selected real engine/model/transforms,12 pytest subtests. Separate entire scientific suite:43 passed,2 skipped,4 warnings after installing scientific test dependencies. These counts overlap; do not add them into a unique total.
- Genuine two-service network workflow passes current checkpoint502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8: Prime/API exact equality, alternate comparison/impact, export/replay exact equality, protected Prime and unavailable-upstream502. This is API end-to-end, NOT browser feature acceptance.
- Unchanged official schema validator at kit commit689c8798bbff7f318a1e74878a6985abc646080a passes all6 list/base64 no-shock/warm/zero requests over real loopback HTTP. Timings0.12–0.26s. Saved audit_official_validator.txt.
- Official repo scanner15/15 with no flags on exact current tree; audit_repo_scan.json. Heuristics and filesystem visibility do not prove originality, security or scientific skill.
- Full repository Ruff check passes. Existing dirty worktree and frontend work preserved.
- pip-audit installed environment result:31 advisory entries across filelock4.1.0 and pip23.0.1; entries include duplicate advisory aliases, not necessarily31 unique defects. Raw dependency_advisories.json. Known advisories are not established reachable exploit paths in this application.

## Findings

### A01 High product correctness — frontend cannot change an existing alternate

Source dashboard/static/index.html:419–423 always submits alt_current without expected_revision. Product backend now correctly requires current revision when changing it. Reproduced actual UI payload sequence: Bay200, Arabian409. The UI must store server revision and send it on edits, handle409 by refetch/reconciliation, and preserve correct stale/error state. Backend hardening is not sufficient to call the product usable.

### A02 High scientific presentation — stale and independently scaled comparisons

Dashboard loadDemo replaces Prime but does not clear activeRolloutAlt or protect against late responses. renderCanvas computes independent min/max per panel. A new Prime can be compared visually to an old alternate; equivalent colors can represent different values. Require atomic context reset, response identity checks, synchronized common scales and complete browser regression tests. This was source confirmed, not browser-executed in this audit.

### A03 High accuracy — rainfall threshold decisions made after rounding

impacts/rainfall.py:114 rounds regional rain before event decisions at141–143 and cumulative sum137. Uniform10.0004mm/day reproduced0 heavy days instead of1. Correct arithmetic must use unrounded values; display formatting is separate. Zero-baseline percent uses artificial0.1 denominator; fractional masks exclude cells<=0.05 in distribution/fractions while their weights still contribute to means. Define count/area semantics explicitly and test fractional/threshold/zero cases.

### A04 High correctness — Prime rainfall card displays alternate accumulation

Dashboard loadImpact chooses alternate when present, then writes data.impact.cumulative_rainfall_mm into Prime-labelled impact-p-cum. It can display alternate amount in both cards. Bind correct Prime and alternate comparison fields and compare independent expected values in browser tests. Pressure differences also use raw Pa while absolute panels use hPa; label/convert consistently.

### A05 Medium contract mismatch — scientific report cannot pass consumer schema

Current c3a_val_benchmark.json matches loaded checkpoint, but contracts/schemas/scientific_report.json incorrectly requires every dataset_split_hashes value to be string. Published report includes integer window counts718,718,0;3 schema errors reproduced. Freeze a typed structure for actual hashes and counts with Vicky, update producer/consumer tests. Do not drop counts or stringify them just to bypass validation. No reports/science/summary.json exists; dashboard observatory currently has hardcoded descriptions and no report ingestion.

### A06 Medium security — dependency advisories need triage

Installed filelock4.1.0 has17 advisory entries; reported fixes include4.2.1. pip23.0.1 has14 entries, with fixes varying by advisory. These belong to the isolated audit environment, not a demonstrated final Linux image snapshot. pip is build tooling; lockfile flaws require relevant code paths/threat conditions. Upgrade to a version covering ALL applicable advisories in a clean environment, pip check, rerun tests and audit; record Linux image versions separately. No exploit was attempted and no blanket claim of application compromise is justified.

### A07 Medium security/design — local-only context and overload model

Product contexts use bearer tokens/cookies, not authenticated accounts. Deliberate local-only service defaults mitigate exposure; do not deploy publicly with host0.0.0.0 and call it secure. A caller can create8 retained contexts and exhaust capacity until deletion/expiry; limits bound memory but are not fair multi-user quotas. Document local demo assumptions or implement auth/quotas for public use. Same-origin untrusted script would share local access. Official endpoints must remain organizer-compatible.

### A08 Medium reliability — private framework body-cache dependency

product_api/app.py:127 assigns request._body after streaming. Current Starlette regression tests pass, but this is a private framework integration point with broadly ranged dependencies. Prefer a supported bounded-body ASGI middleware or pin/test framework compatibility before release. Cancellation and slow-client tests cover official server, not every product middleware cancellation race; add dedicated product-path tests before claiming complete lifecycle safety.

### A09 Medium completeness — unsupported UI/product features

No working NetCDF upload, arbitrary intervention controls sending geometry/channel/amplitude, multiple-scenario UI selector, replay-import UI, actual scientific report ingestion or browser-tested regional selection. Existing custom UI sends only preset_type and accepts backend defaults. API replay works, but no dedicated scenario rerun endpoint/UI is present; rerun currently occurs through unchanged scenario submission. Do not mark these features fully done.

### A10 Medium placeholder/provenance — UI and project docs still contain fixed claims

Dashboard line400 says2016 even though actual bundled sample is2011. Observatory hardcodes Compact Residual CNN/threshold descriptions rather than validated checkpoint-linked metrics. docs/ARCHITECTURE.md still contains TBD. reports/science/v4d_dynamics_diagnosis.md includes sha2560000... placeholder; later metric reconciliation contains a real helper hash, so update/remove misleading older claim. Many science docs use machine-specific Windows file links. These are documentation/UI placeholders, not proof model inference is fake.

### A11 Medium offline/scope — marketing tree is separate and network-dependent

Untracked47MB vyoma-frontend/marketing is a lunar-themed website, no package.json found, not served by current product launcher or wired to climate APIs. External Google Fonts and FormSubmit are present; contact form action and JavaScript target differ. Treat as independent unfinished marketing work, remove remote dependencies from any required offline deliverable and verify media/license/provenance before packaging. Do not claim it is the implemented climate dashboard. No external form was submitted by this audit.

### A12 Medium scientific limits — valid forecasts do not mean full scoring robustness

Current c3a reports match checkpoint and record approximate forecast diagnostic9.635/45 on their evaluation convention, not official hidden score. Arabian propagation weakness is documented in Vicky's diagnostics; Bay stable passes714/718 with max normalized response6.48 in report, so not all shocks stable across all historical windows. Scientific improvements/selection remain Vicky-owned. These reports were inspected, not regenerated against external raw data in this audit. Exact source dataset is not present for redoing full historical evaluation.

### A13 Medium release acceptance — Linux and reproducibility gates pending

Docker rehearsal files prepared; Docker/Podman unavailable locally. Need Vicky's actual Linux4-core6GB network-none/read-only evidence. Local official validator now passes but is not a constrained container run. Dependency ranges resolve differently over time; clean Linux image package snapshot/lock, artifact-aware build/package checks and final two-page brief still required. Current git tree has uncommitted/untracked platform changes, so remote teammates do not automatically have this exact implementation.

## Hardcoded values and mocks classification

Legitimate fixed values: official grid/channel order/units, physical validity bounds, preset box definitions and magnitudes, explicit resource caps and warmup synthetic state. These encode requirements, not cheats. Test mocks remain under tests and explicit development flag; production defaults load genuine checkpoint and product rejects mock upstream. Synthetic warmup is not a historical observation. Incorrect hardcodes are UI2016 label and unverified static scientific descriptions, not the actual prediction pipeline.

## Repair order

1. Agree scientific report schema; triage dependency advisories and pin tested environment.
2. Correct impact precision, fractions/percentage semantics and tests.
3. Adapt legacy dashboard context/revisions, stale state, scales, impact labels and genuine provenance; run actual browser E2E for each.
4. Complete input/editor/replay/observatory feature gaps; choose which frontend is authoritative.
5. Replace private middleware body handoff or establish robust compatibility tests, add product cancellation probes.
6. Review Linux rehearsal, perform final packaging/brief and freeze same commit/artifacts.

No claim that everything is in place. Working inference/API and important safety tests are established; full UI accuracy, complete feature scope and release security are not.
