#!/usr/bin/env python3
"""Monsoon Twin — Offline Dashboard Runner (dashboard/serve_dashboard.py).

Launches the product adapter and offline dashboard UI.
"""

import argparse
import logging
import uvicorn

from product_api.app import create_product_app
from serve import load_inference_engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("monsoon.dashboard")


def main() -> None:
    parser = argparse.ArgumentParser(description="Monsoon Twin Offline Dashboard")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host interface to bind (use 0.0.0.0 for LAN)")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument("--artifacts", type=str, default="artifacts", help="Path to artifacts directory")
    parser.add_argument("--dev-mock", action="store_true", help="Use development mock engine")
    args = parser.parse_args()

    engine = load_inference_engine(artifact_dir=args.artifacts, dev_mock=args.dev_mock)
    app = create_product_app(engine=engine)
    logger.info("Serving Monsoon Twin Dashboard at http://%s:%d", args.host, args.port)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
