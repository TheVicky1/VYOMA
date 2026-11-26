# H1 genuine integration implementation and forensic audit

26 November 2026. Local H0 changes preserved. No Vicky-owned scientific implementation or artifacts modified. Pre-existing mock fixture modifications preserved. Source and adversarial test review of hardened official server, contracts and startup; product/dashboard findings from prior audit remain open.

## Checkpoint verification

New checkpoint SHA256 502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8. Checkpoint/static/transform files match manifest; current metadata schema passes. Genuine smoke runs1/10/14 steps, validates physical outputs, exact zero-shock equality, nonzero Bay response, A/B/A equality and input/delta immutability. Smoke/API parity passes. Evidence real_engine_smoke.json. This is not proof of scientific qualification or official shock propagation score.

## Implemented

- Strict startup metadata fields and exact channels/units/grid/context/horizon; genuine checkpoint identity must match manifest checkpoint_sha256. Missing/mismatched engine fails before readiness.
- Repository-relative artifact resolution independent of working directory. CPU explicit, Torch4 threads. Ten-step validated warmup, no production test-fixture import.
- Environment cannot silently enable mock. CLI --dev-mock remains explicit development-only compatibility; never use it for submission.
-8MiB streaming request cap plus Content-Length precheck and5s body-read timeout. Exact typed tensors and horizons. Duplicate JSON keys, unknown fields, invalid shapes/types/nonfinite arrays fail422. Oversize413; slow body408.
- Single admitted simulation, acquired before body read; busy503 rather than unlimited queue. Worker compute/output serialization runs off async event loop. Health stays responsive. Worker releases admission upon completion even if caller cancellation detaches its wait; no automatic replacement worker is spawned for abandoned compute.
- Input errors return generic safe detail. Engine exceptions logged server-side; public500 excludes exception text and private paths. Inference failures do not falsely mark healthy model predictions successful.
- validate_rollout checks shape, floating output, finiteness, nonnegative rain, temperature233.15..333.15 and product tcwv constraint. No silent rain clamping. Validate float32 wire output as well; response below80MiB; canonical JSON lists. Redirects disabled.
- inference_ms spans server request processing through output-list preparation; excludes final response serialization/transfer. External HTTP timings recorded separately.

## Forensic tests

48 selected tests passed (platform plus scientific engine/model/transforms),12 pytest subtests; framework TestClient deprecation warning remains. New tests inject NaN,Inf,cold/hot temperature,negative rain/water,wrong shapes,wrong return types and private-path exceptions. Invalid output returns500 without modifying engine data. Metadata rejection, duplicate/deep malformed JSON, Content-Length and chunked byte limits, admission release, concurrent busy behavior, health responsiveness and actual engine/API tested. Targeted Ruff and git diff --check pass.

Standalone genuine HTTP test launches from /tmp, validates no implicit environment mock override,1/10/14 horizons, repeated exact equality,no redirects and body sizes. Readiness1.576s; ten-day calls103.5ms and102.5ms; maximum14-day body1.72MB. These are single-machine local macOS timings, not Linux constrained6GB/p95 evidence. h1_http_smoke.json records values. The socket harness was run before the final additional checkpoint-identity check; full pytest genuine load covers that final check.

## Remaining risks and phase gates

1. No assertion of zero vulnerabilities. Bounded request size/admission limits application allocation but not all socket connections or OS buffers; public deployment needs perimeter connection limits. Official offline grader sends sequential calls.
2. A hung Torch kernel cannot be safely killed by a thread timeout. Admission remains held, preserving bounded resources, but service requires external process restart. Linux rehearsal should establish healthy checkpoint completes with substantial margin. Do not reset admission merely because HTTP disconnected.
3. 5s body read plus compute is not an internal5s whole-request kill. Organizer external deadline is authoritative; local measured requests have margin. An internal timeout would not cancel CPU kernel and must not create more workers.
4. Official kit validator/scanner not run on this hardened version; no claimed official pass. Linux4-core6GB, offline/read-only mount, full dependency advisory audit and package build remain release gates.
5. Product service still directly loads engine and retains known scenario/replay/CORS/provenance issues. H1 API hardening does not resolve them; audit product integration feature by feature in H3.
6. Artifact paths in Vicky loader include a legitimate ../checkpoints reference; manifest is trusted repository content, never a user upload. Do not expose artifact selection remotely. Further loader security review belongs to scientific owner.
7. Health means startup succeeded, not proof of future forecast skill. Scientific invalid output is an explicit500 and must be fixed by Vicky rather than hidden in transport.
8. Runtime dependency snapshot is macOS-specific. Linux package compatibility/locks remain to verify; no claim of universal deployment reproducibility.

## Gate decision

Genuine H1 implementation and local adversarial/socket evidence substantially strengthened. Do not call final H1 release acceptance complete until official validator and constrained-runtime rehearsal pass. H2 scientific scoring still requires Vicky's reports. H3/dashboard feature acceptance not started by this change.

## Reproduce

- /tmp/monsoon-h0-env/bin/python scripts/platform/smoke_real_engine.py
- /tmp/monsoon-h0-env/bin/python scripts/platform/check_h1_http.py
- /tmp/monsoon-h0-env/bin/python -m pytest tests/platform tests/science/test_engine.py tests/science/test_model.py tests/science/test_transforms.py -q
- /tmp/monsoon-h0-env/bin/ruff check serve.py tests/platform/test_h1_hardening.py scripts/platform

No commits, pushes, merges or deployment performed.
