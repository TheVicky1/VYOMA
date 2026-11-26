# Release preparation and acceptance

## Current scope

The local product runs against the genuine C3-A checkpoint. This directory prepares a submission; it does not declare one submitted or scientifically qualified. Keep Vicky's model/training files under his ownership. The marketing site is not an offline application dependency. Do not add public hosting, authentication or external weather calls to close an offline acceptance gate.

## 1. Install and record an environment

Use Python 3.12 (project minimum 3.11). Create a fresh virtual environment. On the tested macOS arm64 platform only:

```sh
python3.12 -m venv /tmp/monsoon-release-env
/tmp/monsoon-release-env/bin/python -m pip install -c requirements/snapshots/macos-py312-tested.constraints.txt --upgrade pip
/tmp/monsoon-release-env/bin/python -m pip install -c requirements/snapshots/macos-py312-tested.constraints.txt -r requirements/dev.txt -r requirements/engine.txt
/tmp/monsoon-release-env/bin/python -m pip install --no-deps --no-build-isolation -e .
/tmp/monsoon-release-env/bin/python -m pip check
```

The base snapshot constraints pin installed versions and include development packages; they are not a portable Linux lock or a hash-locked wheel archive. On Linux preinstall CPU PyTorch using the documented CPU index, install engine/platform requirements, then capture the actual Linux environment. Review/export the generated Linux constraints as `requirements/release-linux.constraints.txt`, rebuild with them, retain the base/image IDs and repeat acceptance. The rehearsal Dockerfile uses that file when present. Until this happens, Linux dependency reproducibility remains open. Do not use the macOS snapshot to assert Linux wheel compatibility.

```sh
python scripts/platform/dependency_snapshot.py capture --output /tmp/monsoon-environment.json
python scripts/platform/dependency_snapshot.py verify --output /tmp/monsoon-environment.json
```

Use `--scope runtime` to capture only the installed transitive runtime requirements (including the selected uvicorn standard extras), separately from the complete development environment. The committed macOS runtime and release-tools snapshots show these distinct scopes. Capture writes adjacent `.constraints.txt` plus JSON with OS, architecture, Python and packages. Verify deliberately checks the complete recorded environment. Install `requirements/release-tools.txt` separately for PDF preparation and dependency auditing; these tools are not inference dependencies. Scan the final installed environment with `python -m pip_audit --local --format json --output /tmp/dependency-audit.json` while network is available at preparation time. Review skipped local-project entries and all advisory results. Runtime does not perform package installation, downloads or vulnerability queries.

## 2. Prepare official tooling once, before offline testing

```sh
python scripts/platform/prepare_official.py --output /tmp/monsoon-official
```

This is an explicit networked preparation step. The six modules are fetched from the pinned commit and checked against `scripts/platform/official_sources.json`. They are never added to serving imports or copied into the submission as our code. A digest mismatch stops preparation. The official checks verify exact module bytes again before importing them.

## 3. Run local consolidated acceptance

Provide Node on PATH and `PLAYWRIGHT_MODULE` pointing to an installed Playwright package; optionally set `BROWSER_EXECUTABLE`. Browser installation is a preparation step and is never attempted by acceptance.

```sh
python scripts/platform/accept_release.py --output /tmp/monsoon-acceptance-001 --official-dir /tmp/monsoon-official
```

Use a new empty output directory. The runner generates the release manifest, checks dependencies, records the environment, runs lint on the declared application/release source bundle and the complete pytest suite, genuine 1/10/14 engine smoke, official HTTP, product HTTP, official validator/scanner and browser acceptance. It verifies that source/artifact/environment identity remains unchanged at the end. Process groups are bounded and cleaned up on timeout/failure. It does not terminate unrelated services.

Outputs include `summary.json`, `SUMMARY.md`, logs, pytest counts/XML, artifact manifest, environment constraints, actual screenshots and official-tool evidence. `MONSOON_EVIDENCE_DIR` redirects standalone smoke outputs too. Final-run output must be outside the checkout so read-only execution and clean status are not invalidated by generated reports.

Exit meanings:

- `0` in development means no stage failed; inspect the summary because blocked gates produce `partial`, not final acceptance. `local_acceptance_passed` also requires browser and official tooling.
- `1` means a stage or integrity check failed.
- `2` in final mode means mandatory evidence is blocked.
- Missing prerequisites are never promoted to passes. Pytest skips are recorded explicitly and do not establish scientific qualification.

The genuine-browser suite stops only the official server started by its own runner to verify failure handling. It ends after displaying a safe upstream error; the next runner starts fresh processes. This is deliberate test fault injection, not a production shutdown feature.

## 4. Freeze and verify artifacts

```sh
python scripts/platform/release_manifest.py generate --manifest /tmp/monsoon-release.json
python scripts/platform/release_manifest.py verify --manifest /tmp/monsoon-release.json
```

The manifest verifies checkpoint/static/transform hashes, metadata schema, matching validation/shock reports, report counts, demo input and required source paths. It records source commit/dirty state, environment and official commit. Source additions/removals/changes within the declared bundle invalidate verification. Symlinks, unresolved LFS pointers and missing or mismatched artifacts are rejected. Required files have a conservative combined 2 GB ceiling. This is a declared required-file inventory, not a guarantee about unrelated files in a public repository: review the entire final Git tree for archives, secrets and accidental binaries as well.

## 5. Obtain final reviews and constrained evidence

Vicky supplies the promoted checkpoint bundle, matched science reports and explicit science review. Re-run all local acceptance after promotion. Do not swap only `model.pt`, retain stale reports or clip invalid output in our wrapper.

Run the constrained Linux procedure in `../product/VICKY_DOCKER_REHEARSAL.md`. The strengthened harness verifies repository write denial, exact four-core CPU quota, memory limit/peak, actual source/artifact identity, official tooling, physical outputs, at least ten ten-day requests with p50/p95/max and unchanged inventory. Export container inspect JSON; a success screenshot alone is insufficient. It has not run on Harshita's machine.

Record explicit reviews in a copy of `reviewed-evidence.example.json`. Compute `inventory_sha256` as SHA-256 of `json.dumps(manifest['files'], sort_keys=True).encode()` from the final manifest. Every evidence path is relative to the review file, stays inside that directory and has a SHA-256 digest. Linux and container records undergo additional checks. Approvals are accountable human attestations, not cryptographic signatures or proof of hidden qualification. Never fill them merely to make a gate green.

## 6. Protected-main release

Preserve independent work; review and commit Harshita-owned changes on the existing feature branch. Do not bulk-stage the independent marketing project or scientific changes. Open the protected-main PR, complete CI/review and merge through the required workflow. We have not performed those external Git operations in this task.

Original-code MIT licensing is recorded in root LICENSE/NOTICE. Complete third-party/data attribution review, finalize and visually render the two-page PDF with Vicky, verify repository visibility and actual organizer deadline/timezone, then freeze the resulting commit. Final evidence and reviews must reference that exact commit and required-file inventory. Re-run after any code, dependency or artifact change.

```sh
python scripts/platform/accept_release.py --final --output /tmp/monsoon-final-001 --official-dir /tmp/monsoon-official --reviewed-evidence /tmp/release-review/reviewed-evidence.json
```

Final mode rejects dirty checkouts and development manifests. It requires passed local tests plus explicit science, constrained-Linux and submission review gates. Submission review requires a non-draft PDF of at most two pages, verified public-repository/deadline declarations and evidence files. Actual submission is a separate user action; retain confirmation and the submitted repository/PDF identities.

Independent marketing work is deliberately outside the declared runtime bundle. Root CI may still lint the entire repository; any failure there remains a final PR blocker even when application-scoped acceptance passes. Do not modify another owner's active marketing files to conceal that distinction.

## Incoming model preflight

Before replacing the active bundle, follow MODEL_HANDOFF.md and run scripts/platform/check_model_handoff.py against a separate stable candidate directory. This read-only check never promotes files. No PR or merge is authorized by the current repository-cleanup task.
