"""Monsoon Twin — Product Adapter Service (product_api/app.py).

Provides multi-scenario orchestration, inputs, presets, comparisons,
rainfall impact exploration, and deterministic scenario export.
Runs independently of the official benchmark server.
"""

from __future__ import annotations

import logging
import os
import threading
import json
import secrets
import time
from product_api.request_validation import validate_product_body
from product_api.body_limit import BoundedProductBody
from product_api.origins import frontend_origins
from product_api.scientific_context import training_context
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from contracts.engine import (
    CHANNELS,
    canonical_tensor_hash,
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
from product_api.inputs import load_demo_input, validate_user_input, load_netcdf_payload
from contracts.engine import validate_steps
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

    # One explicit policy for browser preflight and actual API requests.
    allow_origins = frontend_origins(os.getenv("MONSOON_CORS_ORIGINS", ""))
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Context-ID"],
        expose_headers=["X-Context-ID"],
    )

    manager = ScenarioManager(engine=engine)
    app.state.manager = manager
    app.state.engine = engine
    mutation_gate = threading.Lock()

    contexts = {}
    app.state.contexts = contexts

    @app.middleware("http")
    async def bound_product_mutations(request, call_next):
        if not request.url.path.startswith("/api/") or request.url.path == "/api/health":
            return await call_next(request)
        origin = request.headers.get("origin")
        if origin and origin not in (*allow_origins, str(request.base_url).rstrip("/")):
            return JSONResponse({"detail":"Origin not permitted"}, status_code=403)
        mutation = request.method in ("POST", "DELETE")
        if mutation and not mutation_gate.acquire(blocking=False):
            return JSONResponse({"error": "Busy", "detail": "Product operation already running"}, status_code=503)
        try:
            now = time.monotonic()
            for key in list(contexts):
                if now - contexts[key][1] > 1800:
                    del contexts[key]
            token = request.headers.get("x-context-id") or request.cookies.get("monsoon_context")
            previous_token = token
            initializing = request.url.path in ("/api/inputs/demo", "/api/inputs/validate", "/api/inputs/netcdf", "/api/scenarios/import")
            if token and token not in contexts and not initializing:
                return JSONResponse({"detail":"Context missing or expired"}, status_code=404)
            if initializing:
                if len(contexts) >= 8 and previous_token not in contexts:
                    return JSONResponse({"detail":"Context capacity reached; delete or expire a context"}, status_code=503)
                token = secrets.token_urlsafe(32)
                selected = ScenarioManager(engine)
            elif token in contexts:
                selected = contexts[token][0]
            else:
                selected = ScenarioManager(engine)
                if mutation:
                    return JSONResponse({"detail":"Initialize a context first"}, status_code=400)
            request.state.manager = selected
            request.state.context_id = token
            if mutation:
                try:
                    def unique(pairs):
                        obj={}
                        for key,value in pairs:
                            if key in obj:
                                raise ValueError('Duplicate field')
                            obj[key]=value
                        return obj
                    body = json.loads(await request.body() or b'{}', object_pairs_hook=unique)
                    validate_product_body(request.url.path, body)
                except (ValueError,TypeError,RecursionError):
                    return JSONResponse({"detail":"Invalid product request"}, status_code=422)
            response = await call_next(request)
            if response.status_code < 400 and selected.active_context is not None:
                if initializing and previous_token in contexts:
                    contexts.pop(previous_token, None)
                contexts[token] = (selected, now)
                response.set_cookie("monsoon_context", token, httponly=True, samesite="strict", max_age=1800)
                response.headers["X-Context-ID"] = token
            return response
        finally:
            if mutation:
                mutation_gate.release()


    static_dir = Path(__file__).resolve().parent.parent / "dashboard" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

        @app.get("/")
        async def serve_index() -> FileResponse:
            index_path = static_dir / "index.html"
            return FileResponse(index_path)

    @app.exception_handler(HTTPException)
    async def product_http_error(request, exc):
        codes = {400:"InvalidState",404:"NotFound",409:"RevisionConflict",413:"TooLarge",422:"InvalidInput",502:"UpstreamFailure",503:"Busy"}
        return JSONResponse({"error":codes.get(exc.status_code,"RequestError"),"detail":str(exc.detail)},status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def product_request_error(request, exc):
        return JSONResponse({"error":"InvalidInput","detail":"Invalid request parameters"},status_code=422)

    @app.get("/api/health")
    async def product_health():
        try:
            if hasattr(engine,"check_ready"):
                ready = await run_in_threadpool(engine.check_ready)
                if not ready:
                    return {"status":"busy","model_hash":engine.metadata()["model_hash"]}
            return {"status":"ready","model_hash":engine.metadata()["model_hash"],"execution_policy":"one mutation; reject overload"}
        except Exception:
            return JSONResponse({"status":"upstream_unavailable","detail":"Engine unavailable or changed"},status_code=503)

    @app.get("/api/context")
    async def context_status(request: Request):
        current=request.state.manager.active_context
        if current is None:
            raise HTTPException(404,"Initialize input context")
        return {"context":current.to_dict(),"limits":{"contexts":8,"scenarios_per_context":4,"retained_runs":16,"idle_seconds":1800},"history_summary":{"shape":[3,6,32,36],"units":UNITS,"channels":CHANNELS}}

    @app.get("/api/runs/{run_id}")
    async def run_status(run_id: str, request: Request):
        run=request.state.manager.runs.get(run_id)
        if run is None:
            raise HTTPException(404,"Run missing or evicted; rerun the scenario")
        return run.to_dict(include_rollout=False)

    @app.post("/api/scenarios/{scenario_id}/run")
    async def rerun(scenario_id: str, request: Request):
        manager=request.state.manager
        config=manager.scenarios.get(scenario_id)
        if config is None:
            raise HTTPException(404,"Scenario not found")
        body=await request.json() if await request.body() else {}
        if body.get("expected_revision")!=config.revision:
            raise HTTPException(409,"Refresh scenario revision before running")
        previous=manager.latest_run(scenario_id)
        run=await run_in_threadpool(manager.execute_scenario,scenario_id,body.get("force",False))
        if run.state!="succeeded":
            raise HTTPException(502,"Simulation failed; current output unavailable")
        return {"scenario":config.to_dict(),"run":run.to_dict(),"reused":run is previous}

    @app.exception_handler(ValueError)
    async def invalid_product_value(request, exc):
        return JSONResponse({"detail":"Invalid product value or incompatible context"}, status_code=422)

    @app.get("/api/metadata")
    async def get_metadata(request: Request) -> JSONResponse:
        """Return engine metadata, coordinates, channels, and available presets."""
        manager = request.state.manager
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
                "metadata_kind":"loaded_identity_not_live_health",
                "limits":{"contexts":8,"scenarios_per_context":4,"retained_runs":16,"idle_seconds":1800},
            }
        )

    @app.post("/api/inputs/demo")
    async def init_demo_input(request: Request) -> JSONResponse:
        """Load bundled minimal demonstration input (P02) and run Prime scenario."""
        manager = request.state.manager
        history, phase, steps, meta = load_demo_input()
        body = await request.json() if await request.body() else {}
        steps = validate_steps(body.get("steps", steps))
        context = manager.set_context(
            history=history,
            phase=phase,
            steps=steps,
            source_provenance=meta["provenance"],
            observed_dates=meta["dates"],
        )
        # Execute default Prime run
        prime_run = await run_in_threadpool(manager.execute_scenario, "prime")
        if prime_run.state != "succeeded":
            raise HTTPException(502, "Upstream simulation failed; no valid result stored")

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

        manager = request.state.manager
        dates = body.get("observed_dates")
        prov = body.get("provenance", "user_upload")
        context = manager.set_context(
            history=history,
            phase=phase,
            steps=steps,
            source_provenance=prov,
            observed_dates=dates,
        )
        prime_run = await run_in_threadpool(manager.execute_scenario, "prime")
        if prime_run.state != "succeeded":
            raise HTTPException(502, "Upstream simulation failed; no valid result stored")

        return JSONResponse(
            content={
                "message": "User input validated and Prime scenario simulated successfully",
                "context": context.to_dict(),
                "prime_run": prime_run.to_dict(include_rollout=True),
            }
        )

    @app.get("/api/scenarios")
    async def list_scenarios(request: Request) -> JSONResponse:
        """List all active scenarios and their latest run status."""
        manager = request.state.manager
        items = []
        for s_id, s_cfg in list(manager.scenarios.items()):
            run = manager.latest_run(s_id)
            items.append(
                {
                    "config": s_cfg.to_dict(),
                    "latest_run": run.to_dict(include_rollout=False) if run else None,
                }
            )
        return JSONResponse(content={"scenarios": items})

    @app.post("/api/interventions/preview")
    @app.post("/api/scenarios")
    async def create_scenario(request: Request) -> JSONResponse:
        """Create or update an alternate scenario."""
        manager = request.state.manager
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

        if request.url.path == "/api/interventions/preview":
            import numpy as np
            return {"delta":delta.tolist(), "delta_hash":canonical_tensor_hash(delta), "changed_cells":int(np.any(delta != 0,axis=0).sum()), "channels":[{"name":name,"min":float(delta[i].min()),"max":float(delta[i].max())} for i,name in enumerate(CHANNELS)]}
        if scenario_id == "prime":
            raise HTTPException(400, "Prime is immutable")
        expected = body.get("expected_revision")
        current = manager.scenarios.get(scenario_id)
        if current is not None and (current.physical_delta_hash != canonical_tensor_hash(delta) or current.name != name) and current.revision != expected:
            raise HTTPException(409, "Scenario revision conflict")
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
        run = await run_in_threadpool(manager.execute_scenario, scenario_id)
        if run.state != "succeeded":
            raise HTTPException(502, "Upstream simulation failed; no valid result stored")

        return JSONResponse(
            content={
                "context_hash":manager.active_context.context_hash,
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

        manager = request.state.manager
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

        manager = request.state.manager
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
                "context_hash":manager.active_context.context_hash,
                "scenario_id": scenario_id,
                "impact": impact,
                "comparison": comparison,
            }
        )

    @app.post("/api/scenarios/export")
    async def export_scenarios(request: Request) -> JSONResponse:
        """Export scenario bundle with SHA-256 integrity hash for deterministic replay."""
        manager = request.state.manager
        try:
            bundle = manager.export_scenario_bundle()
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
        return JSONResponse(content=bundle)

    @app.get("/api/science-report")
    async def science_report(kind: str = "validation"):
        if kind not in ("validation", "shocks"):
            raise HTTPException(422,"Unknown report kind")
        from jsonschema import Draft202012Validator
        root = Path(__file__).resolve().parents[1]
        model_hash = engine.metadata()["model_hash"]
        candidates = sorted((root / "reports/science").glob("*_val_benchmark.json" if kind == "validation" else "*_shock_benchmark.json"))
        schema = json.loads((root / "contracts/schemas/scientific_report.json").read_text())
        for file in candidates:
            try:
                report = json.loads(file.read_text(), parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite report value")))
            except (OSError, ValueError):
                continue
            if report.get("checkpoint_hash") == model_hash:
                if list(Draft202012Validator(schema).iter_errors(report)):
                    continue
                counts = report["dataset_split_hashes"]
                if counts["window_count_total"] != counts["window_count_succeeded"]+counts["window_count_failed"]:
                    continue
                return {"kind":"recorded_validation" if kind == "validation" else "recorded_shocks", "source":file.name, "report":report, **training_context(root,model_hash,report)}
        raise HTTPException(404, "No compatible validated scientific report")

    @app.delete("/api/context")
    async def delete_context(request: Request):
        contexts.pop(request.state.context_id, None)
        request.state.manager.active_context = None
        response = JSONResponse({"deleted": True})
        response.delete_cookie("monsoon_context")
        return response

    @app.post("/api/inputs/netcdf")
    async def netcdf_input(request: Request):
        body = await request.json()
        try:
            payload = await run_in_threadpool(load_netcdf_payload, body["file_b64"])
            payload["steps"] = validate_steps(body.get("steps",10))
            history,phase,steps = validate_user_input(payload)
            context = request.state.manager.set_context(history,phase,steps,payload["provenance"],payload["observed_dates"])
        except (ValueError,KeyError,TypeError,OSError):
            raise HTTPException(422,"Invalid three-day NetCDF") from None
        run = await run_in_threadpool(request.state.manager.execute_scenario,"prime")
        if run.state != "succeeded":
            raise HTTPException(502,"NetCDF forecast failed")
        return {"context":context.to_dict(),"prime_run":run.to_dict()}

    @app.post("/api/scenarios/import")
    async def replay(request: Request):
        manager = request.state.manager
        body = await request.json()
        try:
            context = manager.import_bundle(body["bundle"])
        except (ValueError, KeyError, TypeError, OverflowError):
            raise HTTPException(422, "Invalid or incompatible replay") from None
        run = await run_in_threadpool(manager.execute_scenario, "prime")
        if run.state != "succeeded":
            raise HTTPException(502, "Replay inference failed")
        return {"context": context.to_dict(), "prime_run": run.to_dict()}

    app.add_middleware(BoundedProductBody)
    return app
