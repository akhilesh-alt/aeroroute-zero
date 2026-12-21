import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent.parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))
from routing_engine import AeroRouteEngine  # noqa: E402
app = FastAPI(
    title="AeroRoute-Zero API",
    description="Hyper-Local Particulate- and Heat-Aware Dynamic Routing Engine for Hyderabad",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
engine: Optional[AeroRouteEngine] = None
retrain_status: Dict[str, Any] = {
    "is_running": False,
    "last_run": None,
    "last_result": "Never triggered in this session",
}
@app.on_event("startup")
def startup_event():
    global engine
    engine = AeroRouteEngine()
class RouteRequest(BaseModel):
    origin_lat: float = Field(..., example=17.5169)
    origin_lon: float = Field(..., example=78.3816)
    dest_lat: float = Field(..., example=17.4435)
    dest_lon: float = Field(..., example=78.3772)
    profile: str = Field(default="balanced")
    vehicle: str = Field(default="two_wheeler")
    custom_weights: Optional[Dict[str, float]] = Field(default=None)
class RerouteRequest(BaseModel):
    current_lat: float = Field(..., example=17.4950)
    current_lon: float = Field(..., example=78.3930)
    heading_deg: Optional[float] = Field(default=None, example=165.0)
    dest_lat: float = Field(..., example=17.4435)
    dest_lon: float = Field(..., example=78.3772)
    profile: str = Field(default="balanced")
    vehicle: str = Field(default="two_wheeler")
    active_polyline: Optional[List[List[float]]] = Field(default=None)
    custom_weights: Optional[Dict[str, float]] = Field(default=None)
class HazardReportRequest(BaseModel):
    lat: float = Field(..., example=17.4933)
    lon: float = Field(..., example=78.3914)
    hazard_type: str = Field(..., example="construction_dust")
    severity: float = Field(default=1.0, ge=0.1, le=3.0)
    description: Optional[str] = Field(default="Commuter-reported local environmental hazard")
@app.get("/api/health")
def health_check():
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine initializing")
    return {
        "status": "ok",
        "city": "Hyderabad (GHMC + ORR)",
        "nodes": len(engine.nodes_df),
        "edges": len(engine.edges_df),
        "active_hazard_pins": len(engine.hazard_pins),
        "tomtom_live_enabled": bool(os.getenv("TOMTOM_API_KEY")),
        "timestamp_ist": datetime.now().isoformat(),
    }
@app.post("/api/route")
def compute_route(req: RouteRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine not initialized")
    try:
        return engine.compute_dual_routes(
            orig_lat=req.origin_lat,
            orig_lon=req.origin_lon,
            dest_lat=req.dest_lat,
            dest_lon=req.dest_lon,
            profile=req.profile,
            vehicle=req.vehicle,
            custom_weights=req.custom_weights,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Routing failed: {str(exc)}")
@app.post("/api/reroute")
def auto_reroute_on_missed_turn(req: RerouteRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine not initialized")
    deviation_m = 0.0
    if req.active_polyline and len(req.active_polyline) >= 2:
        deviation_m = engine.point_to_polyline_distance_m(
            req.current_lat, req.current_lon, req.active_polyline
        )
        if deviation_m <= 45.0:
            return {
                "rerouted": False,
                "deviation_m": deviation_m,
                "message": "On route within 45m GPS tolerance.",
            }
    try:
        updated = engine.compute_dual_routes(
            orig_lat=req.current_lat,
            orig_lon=req.current_lon,
            dest_lat=req.dest_lat,
            dest_lon=req.dest_lon,
            profile=req.profile,
            vehicle=req.vehicle,
            custom_weights=req.custom_weights,
            heading_deg=req.heading_deg,
        )
        updated["rerouted"] = True
        updated["deviation_m"] = deviation_m
        updated["voice_alert"] = "Off route detected. Recalculated cleanest path ahead."
        return updated
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Auto-reroute failed: {str(exc)}")
@app.get("/api/live-layers")
def get_live_layers():
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine not initialized")
    env_df = engine.refresh_live_environment()
    return {
        "updated_at": datetime.now().isoformat(),
        "traffic_mode": "TomTom Live + Rush-Hour Hybrid"
        if os.getenv("TOMTOM_API_KEY")
        else "OSM Rush-Hour + HITL Hazard Model",
        "zones": env_df.to_dict(orient="records"),
        "hazard_pins": engine.hazard_pins,
    }
@app.post("/api/report-hazard")
def report_hazard(report: HazardReportRequest):
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine not initialized")
    affected = engine.add_hazard_pin(
        lat=report.lat,
        lon=report.lon,
        hazard_type=report.hazard_type,
        severity=report.severity,
        description=report.description,
    )
    return {
        "status": "pinned",
        "affected_road_segments": affected,
        "active_hazard_pins": engine.hazard_pins,
    }
@app.delete("/api/hazards")
def clear_hazards():
    if engine is None:
        raise HTTPException(status_code=503, detail="Routing engine not initialized")
    engine.clear_hazard_pins()
    return {"status": "cleared", "active_hazard_pins": []}
def _run_incremental_finetune():
    global retrain_status, engine
    retrain_status["is_running"] = True
    try:
        script_path = PROJECT_ROOT / "backend" / "ml" / "day4_train_finetune_xgb.py"
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=600,
        )
        if proc.returncode == 0:
            retrain_status["last_result"] = "Success: Spatial XGBoost models re-calibrated."
            engine = AeroRouteEngine()
        else:
            retrain_status["last_result"] = f"Error: {proc.stderr[-300:]}"
    except Exception as e:
        retrain_status["last_result"] = f"Exception: {str(e)}"
    finally:
        retrain_status["is_running"] = False
        retrain_status["last_run"] = datetime.now().isoformat()
@app.post("/api/admin/retrain-weekly")
def trigger_weekly_retrain(background_tasks: BackgroundTasks):
    if retrain_status["is_running"]:
        return {"status": "already_running", "details": retrain_status}
    background_tasks.add_task(_run_incremental_finetune)
    return {"status": "scheduled", "message": "Weekly incremental fine-tuning started."}
@app.get("/api/admin/retrain-status")
def get_retrain_status():
    return retrain_status
