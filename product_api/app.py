"""Monsoon Twin — Product Adapter Service (product_api/app.py).

Provides multi-scenario orchestration, inputs, presets, comparisons,
rainfall impact exploration, and deterministic scenario export.
Runs independently of the official benchmark server.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from contracts.engine import (
    CHANNELS,
    GRID_HASH,
    LATITUDES,
    LONGITUDES,
    NUM_LATS,
    NUM_LONS,
    UNITS,
    ClimateEngine,
)
from impacts.rainfall import (
    calculate_regional_rainfall_impact,
    compare_rainfall_impacts,
    create_region_mask,
    simulate_soil_water_proxy,
)
from product_api.inputs import load_demo_input, validate_user_input
from scenarios.manager import ScenarioManager
from scenarios.presets import (
    create_arabian_preset,
    create_bay_preset,
    create_custom_box_preset,
    create_null_preset,
)

logger = logging.getLogger("monsoon.product_api")


def create_product_app(engine: ClimateEngine) -> FastAPI:
    """Create the FastAPI application for the product service."""
    app = FastAPI(
        title="Monsoon Twin Product Adapter",
        version="1.0.0",
    )

    # Enable CORS for local and LAN frontend development without wildcard+credentials
    cors_env = os.getenv("MONSOON_CORS_ORIGINS", "").strip()
    allow_origins = [o.strip() for o in cors_env.split(",") if o.strip()] if cors_env else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    manager = ScenarioManager(engine=engine)
    app.state.manager = manager
    app.state.engine = engine

    static_dir = Path(__file__).resolve().parent.parent / "dashboard" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/")
        async def serve_index() -> FileResponse:
            index_path = static_dir / "index.html"
            return FileResponse(index_path)

    @app.get("/api/metadata")
    async def get_metadata() -> JSONResponse:
        """Return engine metadata, coordinates, channels, and available presets."""
        meta = engine.metadata()
        presets_info = [
            {
                "id": "bay_warm_ocean",
                "name": "Bay of Bengal (Warm Ocean)",
                "description": "+3.0 K 2m air temperature and +15% TCWV over lat 8-20N, lon 82-94E (144 cells).",
                "type": "official",
            },
            {
                "id": "arabian_monsoon_stall",
                "name": "Arabian Sea (Monsoon Stall)",
                "description": "-40% vector wind magnitude (u10, v10) over lat 8-20N, lon 65-75E (120 cells).",
                "type": "official",
            },
            {
                "id": "null",
                "name": "Null (Zero Intervention)",
                "description": "Zero delta tensor; verifies numerical zero-shock equivalence.",
                "type": "official",
            },
            {
                "id": "custom",
                "name": "Custom Intervention",
                "description": "User-defined bounding box and channel amplitude.",
                "type": "custom",
            },
        ]
        active_ctx = manager.active_context.to_dict() if manager.active_context else None
        return JSONResponse(
            content={
                "model": meta,
                "grid": {
                    "grid_hash": GRID_HASH,
                    "num_lats": NUM_LATS,
                    "num_lons": NUM_LONS,
                    "latitudes": LATITUDES,
                    "longitudes": LONGITUDES,
                    "resolution": "1.0 degree coarse resolution",
                },
                "channels": CHANNELS,
                "units": UNITS,
                "presets": presets_info,
                "active_context": active_ctx,
            }
        )

    @app.post("/api/inputs/demo")
    async def init_demo_input() -> JSONResponse:
        """Load bundled minimal demonstration input (P02) and run Prime scenario."""
        history, phase, steps, meta = load_demo_input()
        context = manager.set_context(
            history=history,
            phase=phase,
            steps=steps,
            source_provenance=meta["provenance"],
            observed_dates=meta["dates"],
        )
        # Execute default Prime run
        prime_run = manager.execute_scenario("prime")

        return JSONResponse(
            content={
                "message": "Demo input loaded and Prime scenario simulated successfully",
                "context": context.to_dict(),
                "demo_meta": meta,
                "prime_run": prime_run.to_dict(include_rollout=True),
            }
        )

    @app.post("/api/inputs/validate")
    async def init_user_input(request: Request) -> JSONResponse:
        """Validate user supplied input, set context, and execute Prime scenario."""
        try:
            body = await request.json()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid JSON: {e}") from e

        try:
            history, phase, steps = validate_user_input(body)
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e

        dates = body.get("observed_dates")
        prov = body.get("provenance", "user_upload")
        context = manager.set_context(
            history=history,
            phase=phase,
            steps=steps,
            source_provenance=prov,
            observed_dates=dates,
        )
        prime_run = manager.execute_scenario("prime")

        return JSONResponse(
            content={
                "message": "User input validated and Prime scenario simulated successfully",
                "context": context.to_dict(),
                "prime_run": prime_run.to_dict(include_rollout=True),
            }
        )

    @app.get("/api/scenarios")
    async def list_scenarios() -> JSONResponse:
        """List all active scenarios and their latest run status."""
        items = []
        for s_id, s_cfg in manager.scenarios.items():
            run = manager.get_latest_successful_run(s_id)
            items.append(
                {
                    "config": s_cfg.to_dict(),
                    "latest_run": run.to_dict(include_rollout=False) if run else None,
                }
            )
        return JSONResponse(content={"scenarios": items})

    @app.post("/api/scenarios")
    async def create_scenario(request: Request) -> JSONResponse:
        """Create or update an alternate scenario."""
        if manager.active_context is None or manager.active_context.input_history is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active input context. Please load demo or upload inputs first.",
            )

        try:
            body = await request.json()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid JSON: {e}") from e

        scenario_id = body.get("scenario_id", "alt_1")
        name = body.get("name", "Alternate Scenario")
        preset_type = body.get("preset_type", "bay_warm_ocean")
        last_day = manager.active_context.input_history[-1]

        delta = None
        region_geo = None
        desc = ""

        if preset_type == "bay_warm_ocean":
            delta, meta = create_bay_preset(last_day)
            desc = meta["description"]
            region_geo = {"lat_range": meta["lat_range"], "lon_range": meta["lon_range"]}
        elif preset_type == "arabian_monsoon_stall":
            delta, meta = create_arabian_preset(last_day)
            desc = meta["description"]
            region_geo = {"lat_range": meta["lat_range"], "lon_range": meta["lon_range"]}
        elif preset_type == "null":
            delta = create_null_preset()
            desc = "Zero shock equivalence check."
        elif preset_type == "custom":
            try:
                lat_min = float(body.get("lat_min", 10.0))
                lat_max = float(body.get("lat_max", 20.0))
                lon_min = float(body.get("lon_min", 75.0))
                lon_max = float(body.get("lon_max", 85.0))
                ch_idx = int(body.get("channel_idx", 0))
                delta_val = float(body.get("delta_val", 2.0))
                is_rel = bool(body.get("is_relative", False))
                delta, meta = create_custom_box_preset(
                    lat_min=lat_min,
                    lat_max=lat_max,
                    lon_min=lon_min,
                    lon_max=lon_max,
                    channel_idx=ch_idx,
                    delta_val=delta_val,
                    is_relative=is_rel,
                    last_day_history=last_day,
                )
                desc = f"Custom perturbation on channel {ch_idx} ({CHANNELS[ch_idx]})"
                region_geo = {"lat_range": [lat_min, lat_max], "lon_range": [lon_min, lon_max]}
            except Exception as e:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e
        else:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown preset_type '{preset_type}'",
            )

        try:
            config = manager.add_or_update_scenario(
                scenario_id=scenario_id,
                name=name,
                delta=delta,
                description=desc,
                region_geometry=region_geo,
            )
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

        # Automatically run the scenario
        run = manager.execute_scenario(scenario_id)

        return JSONResponse(
            content={
                "scenario": config.to_dict(),
                "run": run.to_dict(include_rollout=True),
            }
        )

    @app.post("/api/compare")
    async def compare(request: Request) -> JSONResponse:
        """Compare alternate vs prime scenario rollouts."""
        try:
            body = await request.json()
        except Exception:
            body = {}

        alt_id = body.get("alternate_id", "alt_1")
        prime_id = body.get("prime_id", "prime")

        try:
            result = manager.compare_scenarios(alternate_id=alt_id, prime_id=prime_id)
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

        return JSONResponse(content=result)

    @app.post("/api/impact/rainfall")
    async def get_rainfall_impact(request: Request) -> JSONResponse:
        """Calculate regional rainfall indicators and optional Prime vs Alternate comparison."""
        try:
            body = await request.json()
        except Exception:
            body = {}

        scenario_id = body.get("scenario_id", "prime")
        compare_with_prime = bool(body.get("compare_with_prime", False))
        user_threshold = float(body.get("user_heavy_threshold", 25.0))

        # Optional custom region bounds
        geo = body.get("region_bounds")
        mask = None
        if geo and isinstance(geo, dict):
            lat_min = float(geo.get("lat_min", 8.0))
            lat_max = float(geo.get("lat_max", 28.0))
            lon_min = float(geo.get("lon_min", 68.0))
            lon_max = float(geo.get("lon_max", 90.0))
            mask = create_region_mask(lat_min, lat_max, lon_min, lon_max)

        run = manager.get_latest_successful_run(scenario_id)
        if run is None or run.rollout is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No successful rollout available for scenario '{scenario_id}'",
            )

        impact = calculate_regional_rainfall_impact(
            rollout=run.rollout,
            region_mask=mask,
            user_heavy_threshold=user_threshold,
        )

        # Soil water proxy
        rain_series = impact["timeseries"]["daily_mean_rainfall_mm_day"]
        soil_proxy = simulate_soil_water_proxy(daily_rain_mm=rain_series)
        impact["soil_water_proxy"] = soil_proxy

        comparison = None
        if compare_with_prime and scenario_id != "prime":
            prime_run = manager.get_latest_successful_run("prime")
            if prime_run and prime_run.rollout is not None:
                prime_impact = calculate_regional_rainfall_impact(
                    rollout=prime_run.rollout,
                    region_mask=mask,
                    user_heavy_threshold=user_threshold,
                )
                comparison = compare_rainfall_impacts(prime_impact=prime_impact, alt_impact=impact)

        return JSONResponse(
            content={
                "scenario_id": scenario_id,
                "impact": impact,
                "comparison": comparison,
            }
        )

    @app.post("/api/scenarios/export")
    async def export_scenarios() -> JSONResponse:
        """Export scenario bundle with SHA-256 integrity hash for deterministic replay."""
        try:
            bundle = manager.export_scenario_bundle()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
        return JSONResponse(content=bundle)

    return app
