# Post-training integration reconciliation — 27 November 2026

This is the current platform integration reference after merging science PR16 and platform PR17. Historical frontend/cross-device handoffs describe an older implementation; their direct model loading, --artifacts dashboard flag, wildcard CORS, missing import endpoint and single-session statements must not be used to build the current client.

## Production selection

Vicky's completed C6-A decision and final research audit explicitly **retain C3-A**. Training completion does not mean C6-A was promoted. The root artifacts/manifest.json selects MonsoonResCNN and checkpoint SHA-256 `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`. C5-A and C6-A remain research-only candidates. No artifact substitution or new training is required to integrate the accepted production engine.

Sources: reports/science/c6a_final_candidate_decision.md and reports/science/final_model_research_audit.md. The candidate decision reports better C6-A forecast diagnostics but materially worse Bay warm-ocean behaviour. C3-A also has scientific limitations, including low Arabian full-pass rates and negative longer-lead skill. Neither decision nor local smoke certifies the hidden requests.

## Current runtime and startup

```text
Offline climate dashboard (same product origin)
  -> product_api/app.py -> SimulationClient (bounded loopback HTTP)
  -> official serve.py -> inference.engine -> one genuine CPU model instance
```

Use Python3.11+; the verified environment uses Python3.12. Start from repository root, with complete root artifacts:

```sh
python serve.py --host 127.0.0.1 --port 8000 --artifacts artifacts
python -m dashboard.serve_dashboard --host 127.0.0.1 --port 8080 --simulation-url http://127.0.0.1:8000
```

Run these in separate terminals. The official service is required before the product adapter starts; it is not optional. The dashboard launcher has no --artifacts flag and does not load a second checkpoint. Open http://127.0.0.1:8080. GET /api/health checks live upstream readiness/identity; GET /api/metadata supplies loaded model identity and product metadata, not a substitute for live health.

Default binding is local. Same-device setup is sufficient for model integration and requires no firewall changes. If explicitly sharing the product on a trusted LAN, bind only the product adapter to the intended LAN interface; keep official inference on loopback on that same machine. This is not authenticated public hosting. Do not use the historical hardcoded IP or assume DHCP/firewall state still matches those notes.

## Origin policy and cross-origin context continuity

Default trusted frontend origins are http://127.0.0.1:8080 and http://localhost:8080, plus actual same-origin requests admitted by the API middleware. No wildcard is enabled. For a separate trusted development frontend, set MONSOON_CORS_ORIGINS to a comma-separated list of exact HTTP(S) origins before launching the product service, e.g. http://localhost:5173,http://127.0.0.1:5173. Paths, credentials, wildcard origins, malformed ports and null origins are rejected at startup. CORS preflight and actual request admission use the same configured policy.

Same-origin browser usage retains the HttpOnly context cookie. For cross-origin requests do not assume SameSite cookies will carry: read X-Context-ID from successful initialization and supply it on later API requests. The response exposes that header through CORS. The configured policy allows Content-Type and X-Context-ID and GET/POST/DELETE/OPTIONS; credentialed cross-origin cookies are not enabled. Treat the context token as a capability and do not log/share it. It is not public-user authentication.

## Current client workflow

1. Read /api/metadata and /api/health. Verify selected production model identity.
2. Initialize through POST /api/inputs/demo, /api/inputs/validate or /api/inputs/netcdf. Use the actual fixture dates/phase, not the old handoff's asserted 2016 dates.
3. Retain context identity and Prime output. GET /api/context returns context/units/limits.
4. POST /api/interventions/preview validates a physical tensor without mutating scenarios. POST /api/scenarios creates/updates and runs an alternate. Use expected_revision when changing an existing scenario.
5. POST /api/scenarios/{id}/run supports explicit expected_revision and optional force=true for fresh execution. GET /api/scenarios lists saved configurations/latest run states; GET /api/runs/{id} accesses only retained runs in the current context.
6. Compare and aggregate via POST /api/compare and /api/impact/rainfall. No client-side shock addition before engine inference. No live RMSE without future truth. Rain benchmark is strictly >10 mm/day; the older C6 decision table's >=10 label is not the official scoring predicate.
7. Export and import through POST /api/scenarios/export and /api/scenarios/import. Replay import verifies compatibility and freshly executes Prime; alternates rerun explicitly. DELETE /api/context releases current state.
8. GET /api/science-report?kind=validation or kind=shocks returns matching recorded evidence. Never attach challenger metrics to retained C3-A outputs.

There are eight independent expiring contexts, Prime plus three alternates per context and sixteen retained runs. Mutation overload is rejected, not queued. Restart loses in-memory state. Model/transform/grid changes invalidate incompatible contexts/replays; stop services and restart with one compatible bundle if a future promotion is explicitly approved.

## What was open, and how it closes now

| Earlier open work | Current disposition |
| --- | --- |
| Wait for training/candidate decision | Decision now present: retain genuine C3-A; C6-A completed but rejected for production. No blind promotion. |
| Producer-consumer compatibility after latest science merge | Reverify hashes, metadata, horizons, null, nonzero response, immutability and isolation using current source; evidence in post-training audit. |
| Official schema and shock helper parity | Run pinned byte-verified official validator/scanner plus independent helper differential checks; no sealed data needed. |
| Full product/browser coupling after merge | Genuine official/product processes and Chrome acceptance, including failure recovery and replay, must pass on current code. |
| Cleaned repo and lint issue | Root lint and cleanup are rerun; older audit's unused-import and uncommitted-source statements are historical. |
| Cross-device/API instructions | Superseded by this document and shared explicit origin policy; no duplicate engine or wildcard regression. |
| Dependency compatibility/advisories | Recheck actual verification environment, not Vicky's GPU environment or an old snapshot. |
| Scientific evidence and qualification | Freeze/research evidence is now available; documented limitations and hidden qualification remain separate. Full dataset audit rerun requires the external provided NetCDF. |
| Constrained Linux release | Still requires an actual run, image identity, locked Linux dependency rebuild, cgroup/readonly/network-none evidence, memory and timing records. macOS/Windows successes cannot replace it. |
| Two-page brief | Existing draft is a preparation artifact; refresh against the selected model and final evidence, then obtain final review. |
| Attribution, deadline, repository visibility and submission | Remain explicit final human/release checks. No credentials or dataset rights are inferred. |
| Marketing entry point | Marketing remains independently served; its /explorer link is not proof of a completed production routing/deployment bridge. The tested offline climate product is the product server at port8080. |
| PR/release actions | No new PR, push, merge or public submission is performed by this verification task. |

## Phase interpretation

H0 contracts and H1 genuine local integration are reverified; H3 climate application acceptance is reverified against the merged engine. H2 now has Vicky's completed comparative science and freeze decision, with known weaknesses; hidden qualification is not claimed. H4 remains open until constrained execution, final reviewed brief/attribution and final-commit/submission gates have evidence. Do not turn passing local tests into a statement that every phase is complete.
