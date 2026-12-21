import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple

import requests
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

# ---------------------------------------------------------------------------
# Paths & Storage Setup
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", str(BASE_DIR)))
IMAGE_DIR = DATA_DIR / "captured_images"
DB_PATH = DATA_DIR / "efsb.db"

IMAGE_DIR.mkdir(parents=True, exist_ok=True)
SERVER_START_TIME = datetime.now(timezone.utc)

# ---------------------------------------------------------------------------
# Edge Impulse Configuration (set these in Render -> Environment)
# ---------------------------------------------------------------------------
# EI_API_URL: Optional HTTP inference endpoint (e.g., from Edge Impulse Studio / hosted runner)
# EI_API_KEY: Optional API key if your Edge Impulse endpoint requires x-api-key
# TARGET_LABEL: Exact label name trained in Edge Impulse (case-sensitive)
# CONFIDENCE_THRESHOLD: Set to 0.55 for testing, tune based on Model Testing results
EI_API_URL = os.getenv("EI_API_URL", "").strip()
EI_API_KEY = os.getenv("EI_API_KEY", "").strip()
TARGET_LABEL = os.getenv("TARGET_LABEL", "EFSB_moth").strip()
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.55"))

app = FastAPI(title="EFSB Monitoring API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Matches Streamlit's get_image_bytes(): GET {API_URL}/captured_images/{filename}
app.mount("/captured_images", StaticFiles(directory=str(IMAGE_DIR)), name="captured_images")


# ---------------------------------------------------------------------------
# Database Helpers
# ---------------------------------------------------------------------------
def get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS traps (
                trap_id TEXT PRIMARY KEY,
                name TEXT,
                status TEXT DEFAULT 'Online',
                battery REAL DEFAULT 100.0,
                last_seen TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS captures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trap_id TEXT NOT NULL,
                image_path TEXT NOT NULL,
                moth_count INTEGER DEFAULT 0,
                confidence REAL DEFAULT 0.0,
                infestation_level TEXT DEFAULT 'Low',
                processing_mode TEXT DEFAULT 'fallback',
                captured_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trap_id TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                acknowledged INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                threshold INTEGER DEFAULT 50,
                high_multiplier REAL DEFAULT 1.5,
                critical_multiplier REAL DEFAULT 2.0
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO settings (id, threshold, high_multiplier, critical_multiplier)
            VALUES (1, 50, 1.5, 2.0)
            """
        )
        conn.commit()


init_db()


def get_settings_dict(conn) -> dict:
    row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    if not row:
        return {"threshold": 50, "high_multiplier": 1.5, "critical_multiplier": 2.0}
    return {
        "threshold": int(row["threshold"]),
        "high_multiplier": float(row["high_multiplier"]),
        "critical_multiplier": float(row["critical_multiplier"]),
    }


def classify_infestation(moth_count: int, cfg: dict) -> str:
    threshold = cfg["threshold"]
    high = threshold * cfg["high_multiplier"]
    critical = threshold * cfg["critical_multiplier"]
    if moth_count >= critical:
        return "Critical"
    if moth_count >= high:
        return "High"
    if moth_count >= threshold:
        return "Moderate"
    return "Low"


# ---------------------------------------------------------------------------
# Edge Impulse Inference Helper
# ---------------------------------------------------------------------------
def run_edge_impulse_inference(
    image_bytes: bytes, filename: str
) -> Tuple[Optional[int], Optional[float], str]:
    """
    Sends the captured image to an Edge Impulse HTTP inference endpoint if configured.
    Returns (moth_count, avg_confidence, processing_mode).
    Returns (None, None, "direct") if EI_API_URL is not set or inference fails.
    """
    if not EI_API_URL:
        return None, None, "direct"

    headers = {}
    if EI_API_KEY:
        headers["x-api-key"] = EI_API_KEY

    try:
        resp = requests.post(
            EI_API_URL,
            files={"file": (filename, image_bytes, "image/jpeg")},
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        print("RAW EDGE IMPULSE RESPONSE:", data)

        # Standard Edge Impulse object detection JSON structure
        boxes = (
            data.get("result", {}).get("bounding_boxes")
            or data.get("bounding_boxes")
            or []
        )

        matched_confidences = []
        for box in boxes:
            label = str(box.get("label", ""))
            score = float(box.get("value", box.get("confidence", 0.0)))
            if score >= CONFIDENCE_THRESHOLD and (
                not TARGET_LABEL or label.lower() == TARGET_LABEL.lower()
            ):
                matched_confidences.append(score)

        count = len(matched_confidences)
        avg_conf = (
            round((sum(matched_confidences) / count) * 100.0, 2) if count > 0 else 0.0
        )
        return count, avg_conf, "edge_impulse"

    except Exception as exc:
        print("EDGE IMPULSE INFERENCE ERROR:", exc)
        return None, None, "direct_error"


# ---------------------------------------------------------------------------
# Health Check & Aesthetic Status Page
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def root():
    ei_badge = (
        '<span class="pill ok">Configured</span>'
        if EI_API_URL
        else '<span class="pill warn">Not Configured</span>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Soleil — EFSB Monitoring API</title>
  <style>
    :root {{
      --bg: #0f172a;
      --border: #334155;
      --text: #f8fafc;
      --muted: #94a3b8;
      --emerald: #10b981;
      --emerald-bg: rgba(16, 185, 129, 0.14);
      --amber: #f59e0b;
      --amber-bg: rgba(245, 158, 11, 0.14);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background: radial-gradient(circle at top, #1e293b 0%, #0f172a 65%);
      color: var(--text);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 24px;
    }}
    .card {{
      width: 100%;
      max-width: 560px;
      background: rgba(30, 41, 59, 0.88);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 32px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
      backdrop-filter: blur(10px);
    }}
    .header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 24px;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .logo {{
      width: 42px;
      height: 42px;
      border-radius: 12px;
      background: linear-gradient(135deg, #10b981, #059669);
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 6px 18px rgba(16, 185, 129, 0.3);
    }}
    h1 {{ font-size: 20px; font-weight: 700; letter-spacing: -0.3px; }}
    .sub {{ font-size: 13px; color: var(--muted); margin-top: 2px; }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
    }}
    .pill.ok {{
      background: var(--emerald-bg);
      color: #34d399;
      border: 1px solid rgba(16, 185, 129, 0.35);
    }}
    .pill.warn {{
      background: var(--amber-bg);
      color: #fbbf24;
      border: 1px solid rgba(245, 158, 11, 0.35);
    }}
    .dot {{
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: #10b981;
      box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25);
    }}
    .rows {{
      border-top: 1px solid var(--border);
      border-bottom: 1px solid var(--border);
      padding: 8px 0;
      margin-bottom: 24px;
    }}
    .row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 11px 0;
      font-size: 14px;
    }}
    .row:not(:last-child) {{
      border-bottom: 1px solid rgba(51, 65, 85, 0.55);
    }}
    .label {{ color: var(--muted); }}
    .val {{ font-weight: 600; color: var(--text); }}
    .actions {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }}
    a.btn {{
      text-decoration: none;
      text-align: center;
      padding: 11px 14px;
      border-radius: 10px;
      font-size: 13.5px;
      font-weight: 600;
      transition: transform 0.12s ease, opacity 0.12s ease;
    }}
    a.btn:hover {{ transform: translateY(-1px); opacity: 0.92; }}
    .btn-primary {{
      background: var(--emerald);
      color: #052e16;
    }}
    .btn-secondary {{
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
    }}
    .footer {{
      margin-top: 18px;
      font-size: 12px;
      color: var(--muted);
      text-align: center;
    }}
    code {{
      background: rgba(15, 23, 42, 0.8);
      border: 1px solid var(--border);
      padding: 2px 6px;
      border-radius: 5px;
      color: #34d399;
    }}
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <div class="brand">
        <div class="logo">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 2L2 7l10 5 10-5-10-5z"/>
            <path d="M2 17l10 5 10-5"/>
            <path d="M2 12l10 5 10-5"/>
          </svg>
        </div>
        <div>
          <h1>Soleil API</h1>
          <div class="sub">EFSB Monitoring Backend &middot; Brgy. Wawa, Lumban, Laguna</div>
        </div>
      </div>
      <span class="pill ok"><span class="dot"></span> Online</span>
    </div>

    <div class="rows">
      <div class="row">
        <span class="label">Service</span>
        <span class="val">EFSB Monitoring API</span>
      </div>
      <div class="row">
        <span class="label">Edge Impulse</span>
        <span>{ei_badge}</span>
      </div>
      <div class="row">
        <span class="label">Target Label</span>
        <span class="val">{TARGET_LABEL}</span>
      </div>
      <div class="row">
        <span class="label">Confidence Threshold</span>
        <span class="val">{CONFIDENCE_THRESHOLD:.0%}</span>
      </div>
    </div>

    <div class="actions">
      <a class="btn btn-primary" href="/docs">Open API Docs</a>
      <a class="btn btn-secondary" href="/api/summary">View JSON Summary</a>
    </div>

    <div class="footer">
      ESP32-CAM uploads saved directly at <code>/api/capture</code>
    </div>
  </div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# ESP32-CAM Upload Endpoint
# ---------------------------------------------------------------------------
@app.post("/api/capture")
async def upload_capture(
    file: UploadFile = File(...),
    trap_id: str = Form("TRAP_01"),
    battery: Optional[float] = Form(100.0),
    moth_count: Optional[int] = Form(0),
    confidence: Optional[float] = Form(0.0),
    processing_mode: Optional[str] = Form("direct"),
):
    now = datetime.now(timezone.utc)
    timestamp_str = now.isoformat()

    # Keep original extension (.jpg / .png), default to .jpg
    ext = Path(file.filename or "capture.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png"}:
        ext = ".jpg"

    filename = f"{trap_id}_{now.strftime('%Y%m%d_%H%M%S_%f')}{ext}"
    save_path = IMAGE_DIR / filename

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    with open(save_path, "wb") as f:
        f.write(contents)

    # Run Edge Impulse inference if EI_API_URL is configured; otherwise keep incoming values
    ei_count, ei_conf, ei_mode = run_edge_impulse_inference(contents, filename)
    if ei_count is not None:
        final_count = ei_count
        final_confidence = ei_conf
        final_mode = ei_mode
    else:
        final_count = int(moth_count or 0)
        final_confidence = float(confidence or 0.0)
        final_mode = processing_mode or ei_mode

    with get_db() as conn:
        cfg = get_settings_dict(conn)
        infestation_level = classify_infestation(final_count, cfg)

        # Upsert trap info
        conn.execute(
            """
            INSERT INTO traps (trap_id, name, status, battery, last_seen)
            VALUES (?, ?, 'Online', ?, ?)
            ON CONFLICT(trap_id) DO UPDATE SET
                status = 'Online',
                battery = excluded.battery,
                last_seen = excluded.last_seen
            """,
            (trap_id, f"Trap {trap_id}", float(battery or 0.0), timestamp_str),
        )

        # Save capture record
        conn.execute(
            """
            INSERT INTO captures (
                trap_id, image_path, moth_count, confidence,
                infestation_level, processing_mode, captured_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                trap_id,
                filename,
                final_count,
                final_confidence,
                infestation_level,
                final_mode,
                timestamp_str,
            ),
        )

        # Create alert if threshold exceeded
        if infestation_level in {"Moderate", "High", "Critical"}:
            severity = "critical" if infestation_level == "Critical" else "warning"
            message = (
                f"{infestation_level} infestation detected: "
                f"{final_count} moths in {trap_id}."
            )
            conn.execute(
                """
                INSERT INTO alerts (trap_id, severity, message, acknowledged, created_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (trap_id, severity, message, timestamp_str),
            )

        conn.commit()

    return {
        "status": "saved",
        "filename": filename,
        "image_url": f"/captured_images/{filename}",
        "trap_id": trap_id,
        "moth_count": final_count,
        "confidence": final_confidence,
        "processing_mode": final_mode,
        "infestation_level": infestation_level,
        "captured_at": timestamp_str,
    }


# ---------------------------------------------------------------------------
# Dashboard Read Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/summary")
def get_summary():
    with get_db() as conn:
        total_moths = conn.execute(
            "SELECT COALESCE(SUM(moth_count), 0) AS total FROM captures"
        ).fetchone()["total"]

        latest = conn.execute(
            "SELECT captured_at, infestation_level FROM captures ORDER BY id DESC LIMIT 1"
        ).fetchone()

        traps_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_traps,
                SUM(CASE WHEN status = 'Online' THEN 1 ELSE 0 END) AS active_traps,
                COALESCE(AVG(battery), 0) AS avg_battery
            FROM traps
            """
        ).fetchone()

        unack = conn.execute(
            "SELECT COUNT(*) AS cnt FROM alerts WHERE acknowledged = 0"
        ).fetchone()["cnt"]

    uptime_hours = (datetime.now(timezone.utc) - SERVER_START_TIME).total_seconds() / 3600.0

    return {
        "total_moths": int(total_moths),
        "infestation_status": latest["infestation_level"] if latest else "Low",
        "last_capture": latest["captured_at"] if latest else None,
        "active_traps": int(traps_row["active_traps"] or 0),
        "total_traps": int(traps_row["total_traps"] or 0),
        "avg_battery": float(traps_row["avg_battery"] or 0),
        "unacknowledged_alerts": int(unack),
        "uptime_hours": round(uptime_hours, 2),
    }


@app.get("/api/captures")
def get_captures(limit: int = 1000):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM captures ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/traps")
def get_traps():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM traps ORDER BY trap_id ASC").fetchall()
    return [dict(row) for row in rows]


@app.get("/api/alerts")
def get_alerts():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]


@app.put("/api/alerts/{alert_id}/ack")
def acknowledge_alert(alert_id: int):
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE alerts SET acknowledged = 1 WHERE id = ?",
            (alert_id,),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Alert not found.")
    return {"status": "acknowledged", "id": alert_id}


@app.get("/api/settings")
def get_settings():
    with get_db() as conn:
        return get_settings_dict(conn)


@app.post("/api/settings")
async def update_settings(request: Request):
    form = await request.form()
    threshold = int(form.get("threshold", 50))
    high_multiplier = float(form.get("high_multiplier", 1.5))
    critical_multiplier = float(form.get("critical_multiplier", 2.0))

    with get_db() as conn:
        conn.execute(
            """
            UPDATE settings
            SET threshold = ?, high_multiplier = ?, critical_multiplier = ?
            WHERE id = 1
            """,
            (threshold, high_multiplier, critical_multiplier),
        )
        conn.commit()
    return {
        "status": "updated",
        "threshold": threshold,
        "high_multiplier": high_multiplier,
        "critical_multiplier": critical_multiplier,
    }
