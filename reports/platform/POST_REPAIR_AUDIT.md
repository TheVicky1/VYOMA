# Audit repair implementation and second forensic review

26 November2026. Applied Harshita-owned fixes; no Vicky scientific files/checkpoints modified. Independent vyoma-frontend work preserved, not rewritten. All changes local/uncommitted. This report supersedes the pre-repair findings only for fixes evidenced below.

## Fixed and tested

A01: Dashboard stores scenario revisions and sends expected_revision when editing. Changing Bay to Arabian now succeeds in a real Chrome session.

A02: New inputs clear alternate/revision/run state and reset lead. UI operations serialize; controls disabled during mutation. Shared absolute panel scales use both worlds. Missing alternates clear their canvas. Browser tests verify repeated initialization removes old alternate.

A03: Impact arithmetic retains full precision before event/accumulation decisions;10.0004mm/day counts heavy. Positive fractional cells no longer dropped by0.05 heuristic. Cell exceedance explicitly counts positive-inclusion cells, whereas means use latitude times inclusion weights. Zero baseline percentage=null with reason. Mask/rollout/soil parameter validity added; comparison rejects unequal horizons. Analytic boundary tests pass.

A04: Prime rainfall card uses comparison.prime_cumulative_mm, not alternate amount. Browser compares displayed value to actual backend field. Pressure differences converted to hPa consistently. Numeric impact display rounds only at UI.

A05: Consumer report schema now explicitly models producer hash strings and integer window counts. Current C3-A producer report validates unchanged. New read-only report endpoint selects matching checkpoint, checks schema and count consistency. Observatory shows bounded recorded-validation summary and per-lead actual error/skill; never labels recorded data as live accuracy. Scientific report author review still appropriate, especially older limitations text.

A06: Patched filelock requires Python>=3.11. Root Python minimum updated accordingly; clean3.12 environment built, filelock4.3.1 and pip26.3 installed. Root platform dependencies include patched filelock; Docker build upgrades pip. pip check passes; pip-audit reports no known vulnerabilities in this exact installed environment, raw dependency_advisories_after.json. MacOS environment snapshot is not a portable Linux lock or guarantee against unknown vulnerabilities. Old /tmp/monsoon-h0-env remains an obsolete test environment and must not be used as security baseline.

A07: Local-only product defaults/explicit origins retained, context caps and deletion documented. Public authentication intentionally not invented; do not expose product publicly. Inference grader endpoints unchanged.

A08: Removed request._body workaround. New pure ASGI body limiter bounds incoming product bytes/read time and replays through supported receive interface. Oversized stream and client-cancel recovery tests pass. Full current framework regression passes; no reliance on private body-cache assignments.

A09: Implemented JSON and bounded three-day NetCDF upload, horizon control, custom region/channel/delta controls, backend actual tensor preview with hash, three alternate selector slots, replay import UI, selectable rainfall box and actual report ingestion. JSON/custom/replay browser workflow passes; NetCDF upload tested through API using correctly labelled generated three-day fixture. Not every NetCDF producer or malicious native-file variant is exhaustively tested. No unbounded queue or kernel kill is advertised; overload rejects safely. UI polish/wind-vector overlay/full accessibility are not asserted complete.

A10: Removed false2016 label and synthetic demo provenance, replaced architecture TBD/README scaffolding, replaced unsupported observatory hardcodes with actual record. Dynamic errors use textContent; no untrusted error HTML interpolation. Vicky-owned older science docs still contain obsolete hash/Windows links and some report limitations appear inherited from earlier candidates; notify owner, do not silently rewrite scientific evidence.

A11: Authoritative offline climate app is dashboard/static, served by documented launcher. Separate untracked lunar marketing site excluded from required application and documented as needing separate publication/offline/content review. Its external fonts/forms were not removed because it is independent in-progress frontend work. Do not bundle/publish it as if these issues were resolved.

## Bugs discovered during verification and fixed

- Full raw scientific JSON rendered a huge page and crashed headless screenshot allocation. Replaced with bounded selected summary; no full-window arrays rendered.
- Browser JSON serialization converts1.0 to1, invalidating old text-based replay checksums. Version1.1.0 exports now hash semantic numeric values with exact IEEE754 representation and normalized zero. Legacy1.0.0 import remains supported with legacy checksum. Added integer/float invariance and boolean distinction tests. Browser export-to-import now passes with genuine fresh inference.
- Preview uses actual backend-created tensor, not an independently invented frontend approximation. Preview never creates a scenario or runs the engine.

## Verification results

Clean Python3.12.14 / Torch2.15.0 environment:
- Full suite115 passed,2 skipped,5 warnings,12 pytest subtests. See post_repair_tests.txt. Skips/warnings retained, not claimed passes. Scientific raw dataset benchmarking was not regenerated.
- Ruff full repository passes; git diff --check passes.
- Editable package builds/installs successfully with --no-deps --no-build-isolation; pip check passes. This does not prove a self-contained distributable wheel with external scientific artifacts.
- Genuine two-service HTTP regression passes forecast parity,alternate comparison/impact,Prime protection,exact replay and unavailable-upstream502.
- Actual Chrome headless browser passes genuine demo,preset revision changes,common scales,Prime impact label,stale clearing,report ingestion,JSON upload,custom tensor preview and replay import with no page errors. tests/e2e/audit_repairs.cjs and browser_repair_test.txt. Screenshot inspected locally.
- Unchanged official validator passes all6 canonical/base64 no-shock/warm/zero requests on current server. Official scanner15/15 no flags. audit_official_validator.txt and audit_repo_scan.json.
- Dependency advisory scan: no known vulnerabilities in patched environment. No proof of absence of unknown application flaws or malicious native-parser exploitation.

## Remaining owner or environment gates

A12 scientific score weaknesses/selection remain Vicky-owned; matching report hash is not proof that every historical shock passes. Request scientific report limitation/provenance review. A13 Linux4-core6GB offline/read-only rehearsal and final package/PDF/freeze remain open until Vicky supplies evidence for current source and dependencies. Updated platform requirements/Dockerfile must be included in his next build, not an older local snapshot.

Marketing external submission/font dependencies remain unresolved outside served climate app. Do not expose local bearer-context product publicly. Native NetCDF parsing stays bounded and local with patched dependencies; a hostile public upload service needs a separate sandbox threat review. Scientific report schema compatibility was verified against actual producer without changing producer; formal owner acknowledgement still pending.

No release-ready/no-vulnerabilities claim. Concrete audited product defects above fixed; remaining gates are explicitly bounded and assigned.
