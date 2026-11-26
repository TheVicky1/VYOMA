# H0 reconciliation and genuine CPU smoke

26 November 2026. Merged base bcb08b2 plus local H0 changes. Vicky's scientific files and artifacts were not modified.

## Reconciliation

Actual manifest passes revised engine_metadata JSON schema without translating keys or replacing metadata. Channels, units, coordinates, grid identity, context=3 and max_steps=14 match. Checkpoint, static and transform hashes verified against file contents. model_hash equals actual checkpoint SHA256. Engine signature compatible with platform caller.

Root requirements now compose platform plus engine requirements. Package discovery includes inference and models and declares engine runtime dependencies. This addresses missing engine runtime in root setup; wheel/install validation is not established by source smoke.

Scientific report nested schema still awaits producer agreement. Existing historical handoff statements that no engine exists are superseded by this report. Actual merged engine/checkpoint now runs. No claim that Vicky acknowledged all contract revisions or completed H2.

## Isolated environment

/tmp/monsoon-h0-env uses Python3.10.11 with include-system-site-packages=false. Downloaded dependencies into this environment after sandbox network resolution failed and escalated package download succeeded. CPU explicitly selected; Torch intraop threads4 and interop1. No global package versions changed.

pip check: no broken requirements. Exact installed versions recorded in cpu_smoke_environment.txt as a macOS ARM smoke environment snapshot, not a Linux deployment lock. Source smoke needs numpy torch fastapi uvicorn httpx pyyaml jsonschema; pytest and ruff were installed for checks. Full data-investigation dependencies were not installed or tested in this task.

## Genuine evidence

Run `/tmp/monsoon-h0-env/bin/python scripts/platform/smoke_real_engine.py` from checkout. It validates actual artifact hashes and metadata, runs1/10/14-step CPU predictions, checks physical bounds/finiteness, exact null-vs-zero equality, input/delta immutability, nonzero Bay shock response and A/B/A determinism. The actual model also passes through POST health/simulate using TestClient and produces exactly the direct engine output.

Measured latest ten-step engine call about45ms; in-process API call about110ms. These are single local smoke timings, not p95, network transport, Linux organizer hardware, constrained6GB rehearsal or qualification evidence. Raw measurements and artifact identities are in real_engine_smoke.json.

34 selected platform and engine/model/transform tests pass;12 pytest subtests pass;5 framework deprecation warnings. Ruff passes contracts and new smoke script. git diff --check passes. Full repository lint, full science investigation suite, dependency vulnerability audit and official evaluator were not run.

## Remaining gates

- H0 metadata compatibility is demonstrated by real producer output. Vicky review of revised hashing/report schema remains a coordination item.
- H1 initial genuine integration smoke passes. Full H1 is NOT closed: HTTP output guards, request limits, metadata readiness enforcement, errors, standalone startup, real network tests and packaging audit still need strengthening.
- Model nonzero shock response is not evidence that official localization/propagation checks pass. Scientific H2 remains Vicky-owned.
- Existing dashboard direct-model loading, synthetic demo provenance, replay/lifecycle and rendering audit findings remain open. No dashboard feature was changed here.
