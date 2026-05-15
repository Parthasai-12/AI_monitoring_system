import os
import io
import csv
import json
import time
import asyncio
import base64
import logging
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from contextlib import asynccontextmanager

import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse

from vision import VisionPipeline
import crud
from database import engine, Base, SessionLocal, get_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vibrasense")

def _sanitize(obj):
    """Recursively convert numpy types to native Python types for JSON."""
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj

# ── Globals ──────────────────────────────────────────
pipeline: VisionPipeline = None
source_type = "webcam"  # "webcam" or "video"
video_path = None
cap: cv2.VideoCapture = None
server_start_time = time.time()
total_frames_processed = 0
danger_start_time = None
DANGER_DURATION_THRESHOLD = 3  # seconds


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline
    logger.info("Starting VibraSense AI backend...")
    
    # Initialize SQLite Database
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    pipeline = VisionPipeline(device="cpu")
    
    # Load settings from SQLite
    try:
        async with SessionLocal() as db:
            settings = await crud.get_settings(db)
            if not settings:
                # Seed defaults
                await crud.save_setting(db, "warning_threshold", "0.3")
                await crud.save_setting(db, "danger_threshold", "0.7")
                await crud.save_setting(db, "stabilization_enabled", "true")
                settings = await crud.get_settings(db)
                
            pipeline.warning_threshold = float(settings.get("warning_threshold", 0.3))
            pipeline.danger_threshold = float(settings.get("danger_threshold", 0.7))
            pipeline.stabilization_enabled = settings.get("stabilization_enabled", "true") == "true"
    except Exception as e:
        logger.warning(f"Could not load settings: {e}")
        
    logger.info("VibraSense AI backend ready")
    yield
    logger.info("Shutting down VibraSense AI backend")


app = FastAPI(title="VibraSense AI", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")

# Serve snapshots
STATIC_DIR = Path(__file__).parent / "static"
STATIC_DIR.mkdir(exist_ok=True)
SNAPSHOTS_DIR = STATIC_DIR / "snapshots"
SNAPSHOTS_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

def upload_snapshot(filename: str, file_bytes: bytes):
    filepath = SNAPSHOTS_DIR / filename
    with open(filepath, "wb") as f:
        f.write(file_bytes)
    return f"/static/snapshots/{filename}"

# ── Page Routes ──────────────────────────────────────
@app.get("/")
async def serve_landing():
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/dashboard")
async def serve_dashboard():
    return FileResponse(FRONTEND_DIR / "dashboard.html")

# ── Dashboard Stats ──────────────────────────────────
@app.get("/api/dashboard")
async def get_dashboard():
    return {
        "status": "online",
        "source": source_type,
        "uptime": round(time.time() - server_start_time, 1),
        "total_frames": total_frames_processed,
        "fastapi_connected": True,
        "supabase_connected": False, # Local SQLite now
        "device": pipeline.device if pipeline else "unknown",
        "model": "yolov8n",
    }

# ── Source Switching ─────────────────────────────────
@app.post("/api/source")
async def switch_source(body: dict):
    global source_type, video_path, cap
    src = body.get("type", "webcam")
    source_type = src

    if src == "video":
        video_data = body.get("video_data")
        if video_data:
            raw = base64.b64decode(video_data.split(",")[-1] if "," in video_data else video_data)
            tmp_path = os.path.join(tempfile.gettempdir(), "vibrasense_video.mp4")
            with open(tmp_path, "wb") as f:
                f.write(raw)
            video_path = tmp_path
        elif body.get("path"):
            video_path = body["path"]

        if cap is not None:
            cap.release()
        cap = cv2.VideoCapture(video_path)
        pipeline.reset()
    else:
        source_type = "webcam"
        video_path = None
        if cap is not None:
            cap.release()
            cap = None
        pipeline.reset()

    return {"status": "ok", "source": source_type}

# ── Reports ──────────────────────────────────────────
@app.get("/api/reports")
async def api_reports(
    limit: int = Query(50),
    offset: int = Query(0),
    structure_type: str = Query(None),
    threat_level: str = Query(None),
    db = Depends(get_db)
):
    data = await crud.get_reports(db, limit, offset, structure_type, threat_level)
    return {"reports": data}

# ── Alerts ───────────────────────────────────────────
@app.get("/api/alerts")
async def api_alerts(db = Depends(get_db)):
    data = await crud.get_alerts(db)
    return {"alerts": data}

# ── Contacts ─────────────────────────────────────────
@app.get("/api/contacts")
async def api_contacts(db = Depends(get_db)):
    data = await crud.get_contacts(db)
    return {"contacts": data}

@app.post("/api/contacts")
async def api_upsert_contact(body: dict, db = Depends(get_db)):
    result = await crud.upsert_contact(db, body)
    return {"contact": result}

@app.delete("/api/contacts/{contact_id}")
async def api_delete_contact(contact_id: str, db = Depends(get_db)):
    await crud.delete_contact(db, contact_id)
    return {"status": "deleted"}

# ── Notifications ────────────────────────────────────
@app.post("/api/notifications/test")
async def test_notification(body: dict, db = Depends(get_db)):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "contact_name": body.get("name", "Test"),
        "role": body.get("role", "Site Engineer"),
        "email": body.get("email", ""),
        "status": "TEST",
    }
    await crud.insert_alert(db, record)
    return {"status": "ok", "alert": record}

# ── Settings ─────────────────────────────────────────
@app.get("/api/settings")
async def api_get_settings(db = Depends(get_db)):
    settings = await crud.get_settings(db)
    return {"settings": settings}

@app.post("/api/settings")
async def api_save_settings(body: dict, db = Depends(get_db)):
    for key, value in body.items():
        await crud.save_setting(db, key, str(value))

    if pipeline:
        pipeline.warning_threshold = float(body.get("warning_threshold", pipeline.warning_threshold))
        pipeline.danger_threshold = float(body.get("danger_threshold", pipeline.danger_threshold))
        pipeline.stabilization_enabled = str(body.get("stabilization_enabled", pipeline.stabilization_enabled)).lower() == "true"

    return {"status": "ok"}

# ── Export ───────────────────────────────────────────
@app.get("/api/export")
async def export_csv(db = Depends(get_db)):
    data = await crud.get_reports(db, limit=10000)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        "id", "timestamp", "structure_id", "frequency", "amplitude",
        "health_score", "threat_level", "confidence", "snapshot_url"
    ])
    writer.writeheader()
    for row in data:
        writer.writerow(row)

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vibrasense_export.csv"}
    )

# ── WebSocket Stream ─────────────────────────────────
@app.websocket("/ws/stream")
async def ws_stream(websocket: WebSocket):
    global total_frames_processed, danger_start_time, cap

    await websocket.accept()
    logger.info("WebSocket client connected")

    local_cap = None
    try:
        while True:
            try:
                frame = None
                if source_type == "webcam":
                    if local_cap is None or not local_cap.isOpened():
                        local_cap = cv2.VideoCapture(0)
                        if not local_cap.isOpened():
                            black = np.zeros((480, 640, 3), dtype=np.uint8)
                            cv2.putText(black, "WEBCAM UNAVAILABLE - SIMULATION ACTIVE", (60, 240),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 160), 2)
                            frame = black
                    if frame is None:
                        ret, frame = local_cap.read()
                        if not ret or frame is None:
                            frame = np.zeros((480, 640, 3), dtype=np.uint8)
                            cv2.putText(frame, "CAMERA READ FAILED - RETRYING", (100, 240),
                                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 180, 255), 2)
                elif source_type == "video" and cap is not None:
                    ret, frame = cap.read()
                    if not ret:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, frame = cap.read()
                else:
                    await asyncio.sleep(0.1)
                    continue

                if frame is None:
                    frame = np.zeros((480, 640, 3), dtype=np.uint8)

                data = pipeline.process_frame(frame)
                total_frames_processed += 1

                _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                frame_b64 = base64.b64encode(buf.tobytes()).decode("utf-8")

                if data["threat_level"] == "DANGER":
                    if danger_start_time is None:
                        danger_start_time = time.time()
                    elif time.time() - danger_start_time >= DANGER_DURATION_THRESHOLD:
                        await _handle_danger_event(frame, data, websocket)
                        danger_start_time = None
                else:
                    danger_start_time = None

                payload = _sanitize({
                    "type": "frame",
                    "frame": frame_b64,
                    **data,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "uptime": round(time.time() - server_start_time, 1),
                    "total_frames": total_frames_processed,
                })
                await websocket.send_json(payload)
                await asyncio.sleep(0.033)

            except WebSocketDisconnect:
                raise
            except Exception as frame_err:
                logger.warning(f"Frame processing error (continuing): {frame_err}")
                await asyncio.sleep(0.1)

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        if local_cap is not None:
            local_cap.release()

async def _handle_danger_event(frame, data, websocket):
    logger.warning("DANGER threshold sustained — firing event!")

    overlay_frame = pipeline.render_overlay(frame, data)
    _, buf = cv2.imencode(".jpg", overlay_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
    snapshot_bytes = buf.tobytes()

    ts = datetime.now(timezone.utc).isoformat()
    filename = f"danger_{ts.replace(':', '-')}.jpg"

    snapshot_url = upload_snapshot(filename, snapshot_bytes)

    report = {
        "timestamp": ts,
        "structure_id": data.get("class_name", "Unknown"),
        "frequency": data["frequency"],
        "amplitude": data["amplitude"],
        "health_score": data["health_score"],
        "threat_level": "DANGER",
        "confidence": data["confidence"],
        "snapshot_url": snapshot_url or "",
    }

    async with SessionLocal() as db:
        await crud.insert_report(db, report)
        
        try:
            contacts = await crud.get_contacts(db)
            for c in contacts:
                if c.get("enabled"):
                    alert_rec = {
                        "timestamp": ts,
                        "contact_name": c["name"],
                        "role": c.get("role", ""),
                        "email": c.get("email", ""),
                        "status": "FIRED",
                    }
                    await crud.insert_alert(db, alert_rec)
        except Exception as e:
            logger.error(f"Failed to create alerts: {e}")

    snapshot_b64 = base64.b64encode(snapshot_bytes).decode("utf-8")
    await websocket.send_json({
        "type": "ALERT",
        "report": report,
        "snapshot": snapshot_b64,
        "timestamp": ts,
    })

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
