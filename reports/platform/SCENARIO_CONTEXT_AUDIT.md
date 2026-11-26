# Context scenario and replay package audit

26 November2026. Scientific engine and independent frontend trees untouched. Scope is product request/state correctness and API end-to-end acceptance, not full product/browser or H2 acceptance.

## Implemented invariants

- Product contexts have random256-bit tokens, HttpOnly SameSite Strict local cookies and optional X-Context-ID header. Separate clients no longer consume a singleton active context. Context storage capped8, inactivity expiry30min, explicit DELETE /api/context. Initialization/import builds a new manager and commits its context only after successful Prime inference. Failed initialization preserves the old client's context.
- Context numeric history copied and marked read-only; dataclass frozen, phase/dates immutable tuples. Identity includes actual transform and model/grid/schema. Optional observed dates validated consecutive and phase consistent. No Gregorian reconstruction from phase when dates are absent.
- Prime reserved and immutable via alternate endpoint, including replay delta restrictions. Alternate IDs/names/types strict. Changed scenario requires expected_revision; unchanged duplicate submission reuses same successful run. Configuration snapshots frozen and delta copied/read-only.
- Execution snapshots context/config, copies buffers into engine, validates actual output before success. Completed late result is stale if context/config replaced. Failure errors sanitized. One direct manager execution admitted; one product POST mutation admitted; excess requests return503, no unbounded queue or misleading kernel cancellation.
- Maximum4 scenarios/context and16 retained runs/context. Oldest run eviction may remove Prime result; subsequent Prime execution can regenerate it. Comparisons require current successful matching context/revision and matching shapes. No older revision fallback.
- Product JSON read bounded16MiB with5s read timeout, duplicate keys/unknown fields rejected and malformed bodies controlled. Strict finite values, booleans, channel indices, identifiers, bounds and nonempty cell selection. Invalid thresholds/empty regions no longer uncontrolled500. Same-origin or explicit local8080 Origin allowed; untrusted browser Origin rejected, not merely hidden by CORS.
- Export contains actual initial states, phase,horizon,identity,scenario tensors/revisions and output provenance. Import verifies checksum, loaded model/transforms/grid, context hash, scenario identity/hash, reserved Prime and revision. It reconstructs a fresh context, never trusts exported trajectories, and freshly runs Prime. Alternate forecasts are rerun on demand. SHA256 checksum is not authentication.
- Demo uses Vicky's actual bundled training sample and provenance instead of synthetic2016 gradients.

## Evidence

67 platform tests pass,12 pytest subtests, one existing framework deprecation warning. Includes cross-client isolation, Prime overwrite prevention, deletion, malformed requests without state change, exact replay, tamper/model incompatibility rejection, stale late result, bounded run retention, idempotent repeats, optimistic revision conflicts, context capacity/deletion recovery and untrusted Origin rejection.

Actual two-process genuine HTTP workflow with checkpoint502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8 passes Prime/API parity, Bay alternate/comparison/impact, export/import/fresh Prime exact equality, Prime protection and upstream unavailable502. Final optional-date validation added afterward passes all67 tests; fixture input in socket harness has no dates and is unaffected. Targeted lint and diff whitespace checks pass. Raw genuine API evidence in product_http_smoke.json.

## Forensic boundaries and remaining risks

- Context IDs are local bearer capabilities, not authenticated multi-user accounts. Keep product loopback-only. Public multi-user hosting needs explicit auth/authorization/TLS and session policy; none is implied by random IDs.
- Initializing a new context preserves prior contexts until deletion/expiry. At capacity initialization returns503 instead of evicting another user's live data. Client should offer delete/expiry UX; not yet implemented. Server restart loses temporary state; exports provide portability.
- Read-only config/arrays protect normal application mutation; they are not a sandbox against arbitrary trusted Python code. Scientific engine remains a trusted local component.
- POST operations reject concurrent mutation instead of queueing. No active run cancellation endpoint is advertised; disconnect is not guaranteed CPU cancellation. Bounded busy behavior intentionally replaces unimplemented queued/cancelled states for this release until dedicated UI/lifecycle scheduling work.
- Optimistic revision now required for changed existing scenarios; current frontend must send revision. Cookie/header context behavior and409 handling need frontend adaptation before browser acceptance. Header tokens must not be logged/shared. Same-origin default works; independent frontend ports require explicitly reviewed Origin configuration.
- NetCDF upload/parser and corresponding UI remain unimplemented. This package validates JSON only; do not mark complete dataset-upload feature.
- Rainfall arithmetic rounding/zero-baseline percentage and fractional-area issues remain separate impact package. This package validates request shape/bounds but does not claim those scientific formulas are fixed.
- Replay finite request size bounds parse/memory work; exported checksums can be recomputed by users and do not establish true provenance. Raw imported outputs never accepted as fresh forecast.
- Model promotion requires restart and new contexts; transport already rejects changed upstream identities. Linux rehearsal with Vicky remains pending independently.
- Browser stale rendering, map scales, error innerHTML, impact labels and observatory ingestion remain to audit feature by feature. No browser end-to-end claim.
- No complete vulnerability scan or proof of absence of vulnerabilities. Source and adversarial API tests establish the listed invariants only.

## Launch and interface changes

Start genuine official server, then `python -m dashboard.serve_dashboard`. Initialize via POST /api/inputs/demo or /api/inputs/validate. Subsequent operations use returned monsoon_context cookie or X-Context-ID response header. DELETE /api/context releases that context. POST /api/scenarios/import accepts {"bundle": exported_json}. Changed existing alternate requires expected_revision. Latest existing endpoints remain otherwise compatible for first-time creation and same-client usage.

No commits/push/merge performed. Next package is rainfall arithmetic correction, then individual browser features after API contracts are reflected in the frontend.
