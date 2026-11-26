# Release-preparation implementation and follow-up audit

Date: 2026-11-26. Branch: feat/harshita-rehearsal-and-packaging. Changes remain local and uncommitted. This report supersedes earlier local application test counts, not scientific or final release gates.

## Result

The completed declared application/release bundle passes local acceptance from a newly created Python 3.12 environment. Consolidated status is intentionally **partial**: local_acceptance_passed=true, final_release_accepted=false. No final science, constrained-Linux or submission-review attestation was supplied. Preparing a harness is not evidence of running Docker.

Evidence is preserved in reports/platform/release-preparation/, with a digest index. The original run wrote outside the checkout under /tmp/monsoon-release-acceptance-final and verified unchanged source, artifact and environment identity at completion. The required bundle contains 158 files / 3,121,305 bytes, including original-code MIT LICENSE/NOTICE, training code, data tools, scientific launchers/configs, genuine checkpoint/static/transforms, compatible reports, dashboard, tests and submission documents. This inventory excludes independent marketing and redundant candidates; it is not the size of the entire Git repository.

## Implemented scope

- Content-addressed release manifest with source commit/dirty state, engine metadata, model/transform/grid/schema identity, demo identity, matched scientific reports, official source pin, exact environment, file sizes/hashes and conservative size limit. Missing required runtime/training files, tampering, symlinks, LFS pointers and incompatible artifact/report identities fail verification. Final mode requires clean committed source and LICENSE/NOTICE.
- Separate platform-scoped runtime and development/release-tool snapshots. Runtime scope resolves installed transitive requirements and selected extras. Fresh macOS arm64 install succeeded under the tested version constraints; local project reinstall with MIT package metadata and pip check succeeded. Linux locks remain to be generated/rebuilt/tested on Linux. Version constraints are not hash-locked wheel archives or a universal cross-platform lock.
- Explicit networked preparation of unchanged official tooling, verified byte-for-byte against the pinned commit. Old local reference files differed only by whitespace at EOF; new digest anchors use exact upstream bytes. Acceptance itself uses prepared local tooling.
- Consolidated bounded runner: dependency health, environment, declared-source lint, pytest/JUnit counts, genuine engine smoke, genuine official/product HTTP, official validator/scanner, real browser and end-of-run inventory verification. Missing prerequisites are blocked, never passed. Independent gates require source/model/inventory identity plus reviewed, hash-verified evidence. Linux review checks CPU/memory/readiness/request records and container exit/isolation; scientific review requires matching report files; final submission review requires explicit CI/public-repository/deadline/attribution confirmations and a non-draft PDF of at most two pages.
- Timeout/failure cleanup of owned process groups, including descendants. No unrelated services are terminated. Evidence can be redirected outside a read-only checkout. Final mode rejects the dirty development checkout; that negative test is retained separately.
- Regression coverage for expiry, server-state restart, eviction, overlapping clients, tampered replay, failed-run recovery, report identity, missing/tampered release files, unsafe paths, external review identity/digests and stage failure/timeout/child cleanup.
- Browser fault injection stops only the genuine official server started by the browser runner. Failed inference clears alternate and impact output. No uncaught page errors or external requests were observed. Small pressure differences now use scientific notation rather than appearing to be zero; inspector shows signed physical differences. Shared map legend no longer occupies only the Prime card.
- Submission runbook, owner checklist, demo/recovery guide, attribution inventory, review-evidence template, reproducible two-page PDF draft generator and actual genuine-map screenshot. PDF is exactly two pages; both pages were rendered and visually checked. Architecture/splits/metrics/negative-skill text are derived from current matching evidence rather than fixed performance claims. It remains prominently DRAFT and cannot pass final PDF acceptance.
- Harshita explicitly selected MIT for original code. LICENSE/NOTICE and package metadata record it. Third-party/data rights are not relicensed by that choice.

## Verification

- Full pytest: **131 passed, 2 skipped, 6 warnings, 12 subtests passed**. JUnit records 145 cases including subtests and skips; the runner preserves counts without treating skips as science evidence.
- Two skips: external full provided NetCDF absent from the science test's expected sibling path; exact-kit differential science test's expected sibling reference path absent. Official tooling was separately downloaded, digest-verified and executed successfully; this does not turn the skipped differential test into a pass.
- Genuine engine 1/10/14 smoke, input immutability, exact zero shock and repeated Prime isolation: passed.
- Genuine official HTTP and direct/product parity, compare/impact, exact replay, protected Prime and unavailable-upstream rejection: passed.
- Exact official validator: six list/base64 cases passed, no redirects; local response observations about 0.07–0.11s, not constrained-hardware performance claims.
- Exact official repository scan: **15/15, zero flags**; inference files retained in JSON for review.
- Real Chrome: demo, preset revision, common scales, JSON upload, arbitrary custom tensor preview, replay, imported alternate fresh inference, invalid-upload recovery, physical pressure display, readable recorded metrics, genuine upstream failure clearing, no page errors/external requests: passed.
- Declared application/release-source Ruff and whitespace checks: passed.
- Newly installed environment pip check: passed. Advisory scan: zero known advisory entries at scan time. Local editable monsoon-twin has no PyPI advisory record and is explicitly skipped by pip-audit; this code was reviewed/tested separately. Database coverage is not proof of no vulnerabilities.

## Open findings and release dependencies

1. **Independent marketing CI issue:** scripts/process_real_nasa_textures.py, line 3, imports unused PIL.ImageEnhance. This newly added independent file is outside the declared climate/release bundle and was left untouched. Root repository-wide Ruff/CI still flags it. Its owner should remove the unused import or finish the intended use before the final PR can be declared green. Application-scoped lint success does not conceal that CI blocker.
2. **Vicky science review/promotion:** final compatible artifact bundle and review of forecast/rain/structure/shock reports, negative skill, stability failures, data partition integrity and training provenance remain required. No hidden qualification is asserted.
3. **Constrained Linux:** enhanced Docker image/harness is prepared and syntax checked, not Docker-executed here. Need actual read-only/network-disabled four-core/memory-constrained results, peak memory and timing samples, frozen Linux constraints/rebuild, image ID and inspect evidence against final clean source.
4. **Release source/PR:** changes are uncommitted. Protected-main review/CI/merge and clean final-commit acceptance remain open. Any source/checkpoint/dependency change requires corresponding reacceptance. No commit, push, merge or public submission occurred in this task.
5. **Final documents and attribution:** Vicky must review the scientific brief and artifact/data rights; finalize the non-draft two-page PDF after promotion, confirm third-party notices, public repository and actual deadline/timezone, then submit and retain confirmation. User's original-code MIT choice is complete; third-party review is separate.
6. Existing science warnings (empty failed-window diagnostic means, pandas deprecation, tensor scalar conversion) and platform compatibility warnings remain recorded. No Vicky-owned scientific implementation was modified to silence them.
7. Product remains local loopback, deterministic and in-memory. Public-service authentication/TLS, durable multi-user operation, ensemble uncertainty and proven real-world causal claims are not delivered or implied.

No claim of zero mistakes, zero vulnerabilities, Docker success, completed training or final submission readiness is made.
