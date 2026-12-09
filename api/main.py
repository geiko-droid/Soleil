from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
import traceback
import uuid

import cv2
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import numpy as np

# =========================================================
# OPTIONAL YOLO SUPPORT
# =========================================================

ENABLE_YOLO = os.getenv("ENABLE_YOLO", "false").lower() == "true"

if ENABLE_YOLO:
    try:
        from ultralytics import YOLO

        USE_YOLO = True
    except ImportError:
        YOLO = None
        USE_YOLO = False
else:
    YOLO = None
    USE_YOLO = False


# =========================================================
# APPLICATION CONFIGURATION
# =========================================================

app = FastAPI(title="EFSB Monitoring API")
START_TIME = datetime.now(timezone.utc)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR)))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "efsb.db"
IMAGE_DIR = DATA_DIR / "captured_images"
IMAGE_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/captured_images",
    StaticFiles(directory=str(IMAGE_DIR)),
    name="captured_images",
)

MODEL_PATH = Path(
    os.getenv("MODEL_PATH", str(BASE_DIR.parent.parent / "models" / "best.pt"))
)

model = None
if USE_YOLO and MODEL_PATH.exists():
    try:
        model = YOLO(str(MODEL_PATH))
        print(f"YOLO model loaded: {MODEL_PATH}")
    except Exception:
        print("WARNING: YOLO model could not be loaded.")
        traceback.print_exc()
        model = None

if model is None:
    print("Using fallback image detection.")


# =========================================================
# DATABASE CONNECTION AND INITIALIZATION
# =========================================================


def conn():
    connection = sqlite3.connect(str(DB_PATH), timeout=30)
    connection.execute("PRAGMA busy_timeout = 30000;")
    return connection


def init_db():
    connection = conn()
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS captures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trap_id TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                image_path TEXT NOT NULL,
                moth_count INTEGER DEFAULT 0,
                confidence REAL DEFAULT 0.0,
                processing_mode TEXT DEFAULT 'fallback',
                infestation_level TEXT DEFAULT 'Low'
            )
            """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trap_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                message TEXT NOT NULL,
                severity TEXT DEFAULT 'warning',
                acknowledged INTEGER DEFAULT 0
            )
            """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                threshold INTEGER DEFAULT 50,
                high_multiplier REAL DEFAULT 1.5,
                critical_multiplier REAL DEFAULT 2.0
            )
            """)

        connection.execute("""
            INSERT OR IGNORE INTO settings (
                id, threshold, high_multiplier, critical_multiplier
            )
            VALUES (1, 50, 1.5, 2.0)
            """)

        connection.commit()
        print(f"Database initialized: {DB_PATH}")
    except Exception:
        connection.rollback()
        traceback.print_exc()
        raise
    finally:
        connection.close()


init_db()


# =========================================================
# SETTINGS & INFESTATION LEVEL
# =========================================================


def get_settings(connection=None):
    owns_conn = connection is None
    if owns_conn:
        connection = conn()
    try:
        row = connection.execute("""
            SELECT threshold, high_multiplier, critical_multiplier
            FROM settings
            WHERE id = 1
            """).fetchone()

        if row:
            return {
                "threshold": int(row[0]),
                "high_multiplier": float(row[1]),
                "critical_multiplier": float(row[2]),
            }

        return {
            "threshold": 50,
            "high_multiplier": 1.5,
            "critical_multiplier": 2.0,
        }
    finally:
        if owns_conn:
            connection.close()


def level(count: int, settings: dict | None = None, connection=None):
    cfg = settings if settings is not None else get_settings(connection)
    threshold = cfg["threshold"]
    if count >= threshold * cfg["critical_multiplier"]:
        return "Critical"
    if count >= threshold * cfg["high_multiplier"]:
        return "High"
    if count >= threshold:
        return "Moderate"
    return "Low"


# =========================================================
# IMAGE DETECTION
# =========================================================


def fallback_count(data: bytes):
    array = np.frombuffer(data, dtype=np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_GRAYSCALE)

    if image is None:
        raise ValueError("The uploaded image could not be decoded.")

    height, width = image.shape[:2]
    frame_area = max(height * width, 1)
    min_area = max(16.0, frame_area * 0.0016)
    max_area = max(min_area * 10.0, frame_area * 0.25)

    blurred = cv2.GaussianBlur(image, (5, 5), 0)
    _, mask = cv2.threshold(blurred, 75, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )

    valid_contours = [
        contour
        for contour in contours
        if min_area < cv2.contourArea(contour) < max_area
    ]

    count = min(len(valid_contours), 99)
    confidence = 0.25 if count > 0 else 0.0
    return count, confidence


def yolo_count(image_path: Path):
    if model is None:
        raise RuntimeError("The YOLO model is not available.")

    result = model.predict(source=str(image_path), verbose=False)[0]
    boxes = result.boxes

    if boxes is None or len(boxes) == 0:
        return 0, 0.0

    confidences = boxes.conf.detach().cpu().numpy().tolist()
    count = len(confidences)
    confidence = float(np.mean(confidences)) if confidences else 0.0
    return count, confidence


# =========================================================
# ROUTES
# =========================================================


@app.get("/")
def root():
    return {"status": "running", "service": "EFSB Monitoring API"}


@app.get("/api/health")
def health():
    return {
        "status": "running",
        "database_exists": DB_PATH.exists(),
        "image_directory_exists": IMAGE_DIR.exists(),
        "yolo_enabled": model is not None,
    }


@app.get("/api/summary")
def get_summary():
    connection = conn()
    try:
        cfg = get_settings(connection)
        total_moths = connection.execute(
            "SELECT COALESCE(SUM(moth_count), 0) FROM captures"
        ).fetchone()[0]
        trap_rows = connection.execute(
            "SELECT DISTINCT trap_id FROM captures"
        ).fetchall()
        active_traps = len(trap_rows)

        last_capture_row = connection.execute(
            "SELECT captured_at, moth_count FROM captures ORDER BY id DESC LIMIT 1"
        ).fetchone()
        last_capture = last_capture_row[0] if last_capture_row else None

        infestation_status = "Low"
        if last_capture_row is not None:
            infestation_status = level(int(last_capture_row[1]), cfg)

        uptime_hours = round(
            (datetime.now(timezone.utc) - START_TIME).total_seconds() / 3600.0,
            2,
        )

        return {
            "total_moths": total_moths,
            "infestation_status": infestation_status,
            "last_capture": last_capture,
            "active_traps": active_traps,
            "total_traps": max(active_traps, 1),
            "avg_battery": 95.0,
            "unacknowledged_alerts": connection.execute(
                "SELECT COUNT(*) FROM alerts WHERE acknowledged = 0"
            ).fetchone()[0],
            "uptime_hours": uptime_hours,
        }
    finally:
        connection.close()


@app.get("/api/traps")
def get_traps():
    connection = conn()
    try:
        cursor = connection.execute("SELECT DISTINCT trap_id FROM captures")
        trap_ids = [row[0] for row in cursor.fetchall()]
        if not trap_ids:
            trap_ids = ["TRAP_01"]

        traps_list = []
        for tid in trap_ids:
            last_seen_row = connection.execute(
                "SELECT captured_at FROM captures WHERE trap_id = ? ORDER BY id DESC LIMIT 1",
                (tid,),
            ).fetchone()
            traps_list.append({
                "trap_id": tid,
                "name": f"Smart Trap ({tid})",
                "status": "Online",
                "battery": 95.0,
                "last_seen": last_seen_row[0] if last_seen_row else "Never",
            })
        return traps_list
    finally:
        connection.close()


@app.post("/api/capture")
async def capture(request: Request):
    connection = None
    image_path: Path | None = None
    try:
        data = await request.body()
        if not data:
            raise HTTPException(
                status_code=400, detail="Empty image data received."
            )

        trap_id = request.headers.get("X-Trap-Id", "TRAP_01")
        captured_at = datetime.now(timezone.utc)
        filename = (
            f"{captured_at.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.jpg"
        )
        image_path = IMAGE_DIR / filename

        image = cv2.imdecode(
            np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR
        )
        if image is None:
            raise HTTPException(
                status_code=400, detail="Invalid or corrupted image received."
            )

        image_path.write_bytes(data)

        if model is not None:
            count, confidence = yolo_count(image_path)
            processing_mode = "YOLO"
        else:
            count, confidence = fallback_count(data)
            processing_mode = "fallback"

        connection = conn()
        cfg = get_settings(connection)
        infestation = level(count, cfg)
        db_image_path = f"/captured_images/{filename}"

        connection.execute(
            """
            INSERT INTO captures (
                trap_id, captured_at, image_path, moth_count,
                confidence, processing_mode, infestation_level
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trap_id,
                captured_at.isoformat(),
                db_image_path,
                count,
                confidence,
                processing_mode,
                infestation,
            ),
        )

        if count >= cfg["threshold"]:
            existing_alert = connection.execute(
                """
                SELECT id FROM alerts
                WHERE trap_id = ? AND acknowledged = 0
                LIMIT 1
                """,
                (trap_id,),
            ).fetchone()

            if existing_alert is None:
                connection.execute(
                    """
                    INSERT INTO alerts (trap_id, created_at, message, severity)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        trap_id,
                        captured_at.isoformat(),
                        f"{count} moths detected in one capture ({infestation} infestation level).",
                        infestation.lower(),
                    ),
                )

        connection.commit()

        return {
            "ok": True,
            "trap_id": trap_id,
            "moth_count": count,
            "confidence": confidence,
            "processing_mode": processing_mode,
            "infestation_level": infestation,
            "captured_at": captured_at.isoformat(),
            "image": db_image_path,
        }

    except HTTPException:
        if connection is not None:
            connection.rollback()
        if image_path is not None and image_path.exists():
            image_path.unlink(missing_ok=True)
        raise
    except Exception as error:
        if connection is not None:
            try:
                connection.rollback()
            except sqlite3.Error:
                pass
        if image_path is not None and image_path.exists():
            image_path.unlink(missing_ok=True)
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"{type(error).__name__}: {error}"
        )
    finally:
        if connection is not None:
            connection.close()


@app.get("/api/captures")
def get_captures(limit: int = 100):
    if limit < 1 or limit > 1000:
        raise HTTPException(
            status_code=400, detail="Limit must be between 1 and 1000."
        )

    connection = conn()
    try:
        rows = connection.execute(
            """
            SELECT
                id, trap_id, captured_at, image_path, moth_count,
                confidence, processing_mode, infestation_level
            FROM captures
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        columns = [
            "id",
            "trap_id",
            "captured_at",
            "image_path",
            "moth_count",
            "confidence",
            "processing_mode",
            "infestation_level",
        ]
        return [dict(zip(columns, row)) for row in rows]
    finally:
        connection.close()


@app.get("/api/alerts")
def get_alerts():
    connection = conn()
    try:
        rows = connection.execute("""
            SELECT id, trap_id, created_at, message, severity, acknowledged
            FROM alerts
            ORDER BY id DESC
            """).fetchall()

        columns = [
            "id",
            "trap_id",
            "created_at",
            "message",
            "severity",
            "acknowledged",
        ]
        return [dict(zip(columns, row)) for row in rows]
    finally:
        connection.close()


@app.get("/api/settings")
def api_get_settings():
    return get_settings()


@app.post("/api/settings")
async def api_update_settings(request: Request):
    connection = None
    try:
        form_data = await request.form()
        threshold = int(form_data.get("threshold", 50))
        high_mult = float(form_data.get("high_multiplier", 1.5))
        crit_mult = float(form_data.get("critical_multiplier", 2.0))

        connection = conn()
        connection.execute(
            """
            UPDATE settings
            SET threshold = ?, high_multiplier = ?, critical_multiplier = ?
            WHERE id = 1
            """,
            (threshold, high_mult, crit_mult),
        )
        connection.commit()
        return {
            "ok": True,
            "threshold": threshold,
            "high_multiplier": high_mult,
            "critical_multiplier": crit_mult,
        }
    except Exception as e:
        if connection:
            connection.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        if connection:
            connection.close()


@app.put("/api/alerts/{alert_id}/ack")
def ack(alert_id: int):
    connection = conn()
    try:
        cursor = connection.execute(
            "UPDATE alerts SET acknowledged = 1 WHERE id = ?",
            (alert_id,),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Alert not found.")
        connection.commit()
        return {"ok": True, "alert_id": alert_id, "acknowledged": True}
    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail="Failed to acknowledge alert."
        )
    finally:
        connection.close()