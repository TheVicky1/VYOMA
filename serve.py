#!/usr/bin/env python3
"""Monsoon Twin — Official Benchmark API Server (serve.py)

Autonomous execution entrypoint for the official hackathon evaluation.
Independent of dashboard and product services.
Strictly adheres to contracts/INTERFACES.md and PRD v3 Section 22.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from typing import Any, Optional
import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from contracts.engine import (
    CONTEXT_STEPS,
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
    T2M_MAX_K,
    T2M_MIN_K,
    TP_MIN_MM,
    ClimateEngine,
    decode_array,
    validate_phase,
    validate_steps,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("monsoon.serve")


def create_app(engine: Optional[ClimateEngine] = None, error_detail: Optional[str] = None) -> FastAPI:
    """Create the FastAPI application for the official benchmark API."""
    app = FastAPI(
        title="Monsoon Twin Benchmark API",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
    )

    app.state.engine = engine
    app.state.ready = engine is not None
    app.state.error = error_detail
    if engine is not None:
        try:
            meta = engine.metadata()
            app.state.model_name = meta.get("model_name", "unknown")
        except Exception:
            app.state.model_name = "unknown"
    else:
        app.state.model_name = ""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"error": "ValidationError", "detail": str(exc)},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": "HTTPException", "detail": exc.detail},
        )

    @app.get("/health")
    @app.post("/health")
    async def health_check(request: Request) -> JSONResponse:
        """Official health check endpoint.

        Must return HTTP 200 with status 'ready' and 'model_name' only after
        successful artifact verification, model load, and CPU warmup.
        """
        if request.app.state.ready and request.app.state.engine is not None:
            return JSONResponse(
                status_code=status.HTTP_200_OK,
                content={
                    "status": "ready",
                    "model_name": request.app.state.model_name,
                },
            )
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "detail": request.app.state.error or "Engine is warming up or failed to load",
            },
        )

    @app.post("/simulate")
    async def simulate(request: Request) -> JSONResponse:
        """Official simulation endpoint.

        Receives 3-day history [3, 6, 32, 36], doy_sincos [sin, cos], steps 1..14,
        and optional perturbation [6, 32, 36].
        Returns rollout [steps, 6, 32, 36] and inference_ms.
        """
        engine: Optional[ClimateEngine] = request.app.state.engine
        if not request.app.state.ready or engine is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Inference engine is not ready",
            )

        # Parse JSON body safely
        try:
            body = await request.json()
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Malformed JSON body: {e}",
            ) from e

        if not isinstance(body, dict):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Request body must be a JSON object",
            )

        # 1. Validate required fields
        if "init_states" not in body:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Missing required field: 'init_states'",
            )
        if "doy_sincos" not in body:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Missing required field: 'doy_sincos'",
            )
        if "steps" not in body:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Missing required field: 'steps'",
            )

        # 2. Validate steps (must be integer strictly in 1..14, no booleans)
        try:
            steps = validate_steps(body["steps"])
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid steps parameter: {e}",
            ) from e

        # 3. Validate doy_sincos phase
        try:
            phase = validate_phase(body["doy_sincos"])
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid doy_sincos: {e}",
            ) from e

        # 4. Decode and validate init_states: shape (3, 6, 32, 36)
        expected_hist_shape = (CONTEXT_STEPS, NUM_CHANNELS, NUM_LATS, NUM_LONS)
        try:
            history = decode_array(body["init_states"], expected_hist_shape)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid init_states: {e}",
            ) from e

        # 5. Decode and validate perturbation: optional null or shape (6, 32, 36)
        pert_data = body.get("perturbation")
        delta = None
        if pert_data is not None:
            expected_delta_shape = (NUM_CHANNELS, NUM_LATS, NUM_LONS)
            try:
                delta = decode_array(pert_data, expected_delta_shape)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid perturbation: {e}",
                ) from e

        # 6. Execute model rollout with strict timing
        t0 = time.perf_counter()
        try:
            rollout = engine.rollout(
                history_physical=history,
                phase=phase,
                steps=steps,
                delta_physical=delta,
            )
        except Exception as e:
            logger.exception("Engine rollout failed")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Engine inference error: {e}",
            ) from e
        inference_ms = float((time.perf_counter() - t0) * 1000.0)

        # 7. Validate output invariants
        expected_out_shape = (steps, NUM_CHANNELS, NUM_LATS, NUM_LONS)
        if rollout.shape != expected_out_shape:
            logger.error("Engine returned invalid rollout shape %s, expected %s", rollout.shape, expected_out_shape)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Engine returned invalid shape {rollout.shape}, expected {expected_out_shape}",
            )

        # Non-negative precipitation guard
        if (rollout[:, 1, :, :] < TP_MIN_MM).any():
            logger.warning("Engine produced negative precipitation; clamping to >= 0.0")
            rollout[:, 1, :, :] = np.maximum(TP_MIN_MM, rollout[:, 1, :, :])

        # Temperature sanity check
        t2m_min = float(rollout[:, 0, :, :].min())
        t2m_max = float(rollout[:, 0, :, :].max())
        if t2m_min < T2M_MIN_K or t2m_max > T2M_MAX_K:
            logger.warning("Engine produced extreme temperature: [%.2f, %.2f] K", t2m_min, t2m_max)

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "rollout": rollout.tolist(),
                "inference_ms": round(inference_ms, 3),
            },
        )

    return app


def load_inference_engine(artifact_dir: str = "artifacts", dev_mock: bool = False) -> ClimateEngine:
    """Load and warm up the scientific climate engine."""
    if dev_mock or os.getenv("MONSOON_DEV_MOCK", "").lower() in ("1", "true", "yes"):
        logger.warning("Initializing DevMockClimateEngine for local testing / mock evaluation.")
        from tests.platform.fixtures.mock_engine import DevMockClimateEngine

        engine = DevMockClimateEngine(artifact_dir=artifact_dir)
    else:
        try:
            from inference.engine import load_engine

            logger.info("Loading genuine ClimateEngine from %s", artifact_dir)
            engine = load_engine(artifact_dir=artifact_dir, device="cpu")
        except ImportError as e:
            raise RuntimeError(
                f"Scientific engine module 'inference.engine' is not yet implemented: {e}. "
                "For platform/API testing before model delivery, use --dev-mock or set MONSOON_DEV_MOCK=1."
            ) from e

    # Perform single-step warm-up
    logger.info("Performing engine CPU warmup...")
    from tests.platform.fixtures.smoke_data import get_valid_history, get_valid_phase

    dummy_hist = get_valid_history()
    dummy_phase = get_valid_phase()
    _ = engine.rollout(dummy_hist, dummy_phase, steps=1, delta_physical=None)
    logger.info("Engine warmup completed successfully.")
    return engine


def main() -> None:
    """Server CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Monsoon Twin Benchmark Server")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Host interface to bind")
    parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    parser.add_argument("--artifacts", type=str, default="artifacts", help="Path to artifacts directory")
    parser.add_argument("--dev-mock", action="store_true", help="Enable synthetic development mock engine")
    args = parser.parse_args()

    engine = None
    engine_error = None
    try:
        engine = load_inference_engine(artifact_dir=args.artifacts, dev_mock=args.dev_mock)
        meta = engine.metadata()
        model_name = meta.get("model_name", "unknown")
        logger.info("Engine %s is ready on %s:%d", model_name, args.host, args.port)
    except Exception as e:
        engine_error = str(e)
        logger.error("Failed to load engine at startup: %s", e)
        if not args.dev_mock:
            sys.exit(1)

    app = create_app(engine=engine, error_detail=engine_error)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
