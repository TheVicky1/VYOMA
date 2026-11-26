# Product to official simulation client implementation and audit

26 November2026. Package scope: one source of forecasts and validated product transport. No scientific files or checkpoints changed. Existing frontend work left untouched.

## Implementation

Production dashboard launcher now uses product_api.simulation_client.SimulationClient, never load_inference_engine. Run `python -m dashboard.serve_dashboard --simulation-url http://127.0.0.1:8000` after starting `python serve.py --port 8000`. Default product bind127.0.0.1; explicit loopback upstream only. No arbitrary destination, credentials, DNS hostname, path, query, fragment or redirect permitted. HTTP proxy environment ignored. One connection and bounded product client admission; no automatic inference retries.

Official server adds read-only GET /metadata exposing the validated loaded manifest. Existing official POST endpoints unchanged. Client checks ready/name and metadata compatibility at startup and before/after inference. Pins model/transform/grid/schema identity; discards forecast if identity changes. No checkpoint is loaded by product process. Restart product and reload contexts after engine promotion.

Upstream bodies are read incrementally with bounded bytes and request timeouts; metadata64KiB and forecast8MiB. Output decoded to exact requested shape, finite float32, physical bounds and valid timing. Safe service exceptions omit upstream private response bodies. Local context hash now includes actual transformation version.

Product inference calls execute in worker threads instead of event loop. A nonqueued product POST mutation gate serializes mutations and prevents the newly offloaded calls racing shared context mutation. This is a stopgap for current single-context product, not completion of future multi-context lifecycle design. Upstream failed run returns502, not200. CORS uses explicit local8080 origins with credentials off.

## Verification

53 platform tests pass,12 pytest subtests, one framework deprecation warning. New tests reject remote/credentialled/malformed URL configuration, redirects, busy upstream, malformed JSON, physically invalid output, invalid timing and identity changes. Adapter metadata defensive copying and input immutability tested. No automatic retry on failed request.

Real subprocess test runs official server and separate product service over sockets, using genuine checkpoint502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8. Actual observed fixture initializes Prime; output exactly equals direct official forecast. Bay alternate, comparison and rainfall endpoints succeed. Killing official server makes next product scenario return502. Both processes cleaned up. See product_http_smoke.json and scripts/platform/check_product_http.py. This is API end-to-end, not browser acceptance.

Targeted Ruff passes new client/test/harness/launcher. No claim of full repository lint or dependency advisory audit.

## Forensic review and residual work

- Product still holds one shared active context, Prime can still be overwritten by scenario creation, run retention/replay remain incomplete. These are next planned packages, not resolved by transport. Do not expose product service publicly before lifecycle isolation work.
- Restriction to numeric loopback deliberately excludes remote upstream/containers on separate hosts. Official server and product must share host loopback. Container deployment would require an explicitly reviewed fixed-address policy change; never accept upstream URL from browser.
- Client requires new /metadata endpoint, so old official server builds cannot serve this adapter. Deploy both consumer and server from this change together. CLI --artifacts/--dev-mock options removed from product launcher; mock selection now belongs only to explicit official-server development, and production product adapter rejects mock metadata.
- Metadata checks detect ordinary server replacement around a request; they do not cryptographically attest a malicious loopback service. Treat local engine service as trusted and do not allow untrusted local processes to impersonate it. No hot swapping during active requests.
- HTTP per-operation/read timeouts and incremental deadline checks bound stalled/dripping responses, but are not process-level kernel cancellation or a strict whole-product-operation5s timer. Multiple metadata calls add overhead; official grader deadline applies to official endpoint, not entire product orchestration. Official server admission remains bounded on disconnect.
- POST mutation gate provides rejection rather than queueing; configurable lifecycle/cancellation and multi-context ownership remain next work. Do not mark P04 complete.
- Product schemas, body limits, demo provenance, region validation and impact rounding defects from forensic audit remain open. Existing analytic impact tests do not prove accurate arbitrary-region UI.
- Previously loaded local metadata is used for product display; actual new simulation requires revalidation. A stale product page must not be interpreted as live upstream health; dedicated UI/health work remains.
- Browser end-to-end, stale rendering and actual dashboard controls are not tested here. No changes to either independently supplied frontend tree.

## Gate decision

Product HTTP adapter package passes targeted unit and genuine two-service integration checks. Next package: typed bounded product input/context/scenario lifecycle; audit it before extending dashboard. Linux rehearsal remains with Vicky. No commit/push/merge performed.
