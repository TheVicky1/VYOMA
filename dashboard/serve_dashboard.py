#!/usr/bin/env python3
"""Monsoon Twin — Offline Dashboard Runner (dashboard/serve_dashboard.py).

Launches the product adapter and offline dashboard UI.
"""

import argparse
import logging
import uvicorn

from product_api.app import create_product_app
from product_api.simulation_client import SimulationClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("monsoon.dashboard")


def main() -> None:
    parser = argparse.ArgumentParser(description="Monsoon Twin Offline Dashboard")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind (use 0.0.0.0 for LAN)")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument("--simulation-url", default="http://127.0.0.1:8000", help="Fixed local official server origin")
    args = parser.parse_args()

    engine = SimulationClient(args.simulation_url)
    app = create_product_app(engine=engine)
    logger.info("Serving Monsoon Twin Dashboard at http://%s:%d", args.host, args.port)
    try:
        uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    finally:
        engine.close()


if __name__ == "__main__":
    main()
