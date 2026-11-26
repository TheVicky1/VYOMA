# Monsoon Twin architecture

Monsoon Twin predicts daily six-variable states on the official32x36 grid and compares model-conditioned interventions.

The standalone CPU server owns one verified scientific engine. The local-only product service calls that server over fixed loopback HTTP, manages bounded isolated contexts/scenario revisions, computes rainfall indicators and serves the offline dashboard. No database or public hosting is required. In-memory state expires; replay exports preserve experiments.

Flow: browser → product API → official POST /simulate → genuine engine and local artifact bundle. Physical units remain unchanged across API boundaries. Scientific code and artifacts belong to Vicky; product/server/UI integration belongs to Harshita.

Run the official server with `python serve.py --port 8000`, then the product with `python -m dashboard.serve_dashboard`. Product defaults to127.0.0.1:8080. Use Python3.11+; Python3.12 is the rehearsal reference. Do not deploy the local bearer-context service as authenticated public hosting.

The `dashboard/static` app is the functional climate client. The separately authored `vyoma-frontend` tree is not served by this launcher; its marketing content/offline readiness requires separate review. No external forms are required or invoked by the climate dashboard.

See contracts/INTERFACES.md for tensor/phase/identity rules and reports/platform for test evidence and open release gates. A valid API response is not proof of forecast skill or complete scientific causality.
