import os
import zipfile
from pathlib import Path
from io import BytesIO
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st
import plotly.express as px
from PIL import Image

st.set_page_config(
    page_title="EFSB Monitoring System",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE = Path(__file__).resolve().parent.parent
API_URL = st.sidebar.text_input(
    "API Endpoint",
    os.getenv("API_URL", "https://soleil-7rud.onrender.com"),
).rstrip("/")

# ---------------------------------------------------------------------------
# Crisp inline SVG icon library (replaces emojis with clean vector graphics)
# ---------------------------------------------------------------------------
SVG_ICONS = {
    "logo": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>',
    "activity": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "bug": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="6" width="8" height="14" rx="4"/><path d="M19 7l-3 2"/><path d="M5 7l3 2"/><path d="M19 19l-3-2"/><path d="M5 19l3-2"/><path d="M20 13h-4"/><path d="M4 13h4"/><path d="M10 4l1 2"/><path d="M14 4l-1 2"/></svg>',
    "shield": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    "clock": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "zap": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    "radio": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="2"/><path d="M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49m11.31-2.82a10 10 0 0 1 0 14.14m-14.14 0a10 10 0 0 1 0-14.14"/></svg>',
    "battery": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="1" y="6" width="18" height="12" rx="2" ry="2"/><line x1="23" y1="13" x2="23" y2="11"/><line x1="5" y1="10" x2="5" y2="14"/><line x1="9" y1="10" x2="9" y2="14"/></svg>',
    "alert": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "check": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "database": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>',
    "camera": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>',
    "map_pin": '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>',
    "trend": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
}


def icon_svg(name):
    return SVG_ICONS.get(name, SVG_ICONS["activity"])


# ---------------------------------------------------------------------------
# Styling (Modern Slate & Emerald Agri-Tech Theme)
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {
  --sidebar-bg: #0f172a;
  --sidebar-hover: #1e293b;
  --sidebar-border: #1e293b;
  --page-bg: #f4f6f9;
  --card-bg: #ffffff;
  --text-primary: #0f172a;
  --text-secondary: #64748b;
  --border: #e2e8f0;
  --emerald: #10b981;
  --emerald-soft: #ecfdf5;
  --sky: #0284c7;
  --sky-soft: #f0f9ff;
  --amber: #d97706;
  --amber-soft: #fffbeb;
  --rose: #e11d48;
  --rose-soft: #fff1f2;
}

.stApp {
  background: var(--page-bg);
  color: var(--text-primary);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

.block-container {
  padding: 0 2.25rem 2.5rem;
  max-width: 1560px;
}

/* Sidebar */
[data-testid="stSidebar"] {
  background: var(--sidebar-bg);
  border-right: 1px solid var(--sidebar-border);
}
[data-testid="stSidebar"] * {
  color: #cbd5e1;
}
[data-testid="stSidebar"] .stRadio > div {
  gap: 4px;
}
[data-testid="stSidebar"] .stRadio label {
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13.5px;
  font-weight: 500;
  transition: all 0.15s ease;
  border: 1px solid transparent;
}
[data-testid="stSidebar"] .stRadio label:hover {
  background: var(--sidebar-hover);
  color: #f8fafc;
}
[data-testid="stSidebar"] .stRadio label[data-checked="true"],
[data-testid="stSidebar"] .stRadio div[role="radiogroup"] > label:has(input:checked) {
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(16, 185, 129, 0.35);
  color: #34d399;
  font-weight: 600;
}

.brand-box {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 6px 2px 14px;
  border-bottom: 1px solid #1e293b;
  margin-bottom: 14px;
}
.brand-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: linear-gradient(135deg, #10b981, #059669);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #ffffff;
  box-shadow: 0 4px 12px rgba(16, 185, 129, 0.25);
}
.brand-name {
  font-size: 15px;
  font-weight: 700;
  color: #f8fafc !important;
  letter-spacing: -0.2px;
  line-height: 1.2;
}
.brand-sub {
  font-size: 11.5px;
  color: #94a3b8 !important;
}

.sidebar-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: rgba(16, 185, 129, 0.12);
  border: 1px solid rgba(16, 185, 129, 0.3);
  color: #34d399 !important;
  padding: 5px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}
.pulse-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25);
}

/* Top Header */
.topbar {
  background: var(--card-bg);
  margin: 0 -2.25rem 1.75rem;
  padding: 16px 36px;
  border-bottom: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.topbar-title {
  font-size: 20px;
  font-weight: 800;
  color: var(--text-primary);
  letter-spacing: -0.4px;
}
.topbar-sub {
  color: var(--text-secondary);
  font-size: 12.5px;
  margin-top: 2px;
}
.topbar-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  background: #f1f5f9;
  border: 1px solid var(--border);
  color: #334155;
  padding: 6px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.page-title {
  font-size: 25px;
  font-weight: 800;
  color: var(--text-primary);
  letter-spacing: -0.5px;
  margin-top: 6px;
}
.page-sub {
  color: var(--text-secondary);
  font-size: 13.5px;
  margin-bottom: 20px;
}

/* Metric Cards */
.metric-card {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 18px 20px;
  min-height: 138px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.metric-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(15, 23, 42, 0.06);
}
.metric-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.metric-label {
  color: var(--text-secondary);
  font-size: 12.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.4px;
}
.icon-box {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.icon-emerald { background: var(--emerald-soft); color: var(--emerald); }
.icon-sky { background: var(--sky-soft); color: var(--sky); }
.icon-amber { background: var(--amber-soft); color: var(--amber); }
.icon-rose { background: var(--rose-soft); color: var(--rose); }

.metric-value {
  color: var(--text-primary);
  font-size: 28px;
  font-weight: 800;
  margin-top: 14px;
  letter-spacing: -0.6px;
  line-height: 1.1;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.metric-detail {
  color: var(--text-secondary);
  font-size: 12px;
  margin-top: 7px;
}

/* Badges */
.badge {
  display: inline-block;
  border-radius: 999px;
  padding: 3px 10px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.4px;
  text-transform: uppercase;
}
.badge-low { color: #047857; background: #ecfdf5; border: 1px solid #a7f3d0; }
.badge-moderate { color: #b45309; background: #fffbeb; border: 1px solid #fde68a; }
.badge-high { color: #c2410c; background: #fff7ed; border: 1px solid #fed7aa; }
.badge-critical { color: #be123c; background: #fff1f2; border: 1px solid #fecdd3; }

/* Panels */
.panel {
  background: var(--card-bg);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 20px 22px;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.panel-header {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 4px;
}
.panel-title {
  font-size: 15.5px;
  font-weight: 700;
  color: var(--text-primary);
}
.panel-sub {
  color: var(--text-secondary);
  font-size: 12.5px;
  margin-bottom: 14px;
}

/* Status rows */
.stat-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 13.5px;
}
.stat-row:last-child { border-bottom: none; }
.stat-key { color: var(--text-secondary); font-weight: 500; }
.stat-val { color: var(--text-primary); font-weight: 700; }

/* Alert rows */
.alert-item {
  border: 1px solid var(--border);
  border-left: 3px solid var(--amber);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 9px;
  background: #ffffff;
}
.alert-item.critical { border-left-color: var(--rose); }
.alert-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.alert-trap { font-weight: 700; font-size: 13.5px; color: var(--text-primary); }
.alert-msg { font-size: 13px; color: #334155; }
.alert-time { font-size: 11.5px; color: var(--text-secondary); margin-top: 4px; }

/* Buttons & Inputs */
.stButton > button {
  border-radius: 8px;
  font-weight: 600;
  font-size: 13px;
}
div[data-testid="stMetric"] {
  background: #f8fafc;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 14px;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# API Helpers
# ---------------------------------------------------------------------------
def get(path, default=None):
    try:
        response = requests.get(API_URL + path, timeout=15)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.sidebar.warning(f"API request failed for {path}: {error}")
        return default


def put(path, data=None):
    try:
        response = requests.put(API_URL + path, json=data, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.error(f"API error: {error}")
        return None


def get_image_bytes(image_path):
    """Retrieve original image bytes from FastAPI StaticFiles (/captured_images/{filename})."""
    if not image_path:
        return None
    filename = Path(str(image_path)).name
    if not filename:
        return None
    try:
        url = f"{API_URL}/captured_images/{quote(filename, safe='')}"
        response = requests.get(url, timeout=25, headers={"Cache-Control": "no-cache"})
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if content_type and not content_type.startswith("image/"):
            return None
        return response.content or None
    except requests.RequestException as error:
        st.warning(f"Could not load image: {error}")
        return None


def build_images_zip(rows):
    """Bundle all available captured images in `rows` into an in-memory ZIP."""
    buffer = BytesIO()
    added = 0
    seen = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for row in rows:
            image_path = row.get("image_path")
            if not image_path:
                continue
            filename = Path(str(image_path)).name
            if not filename or filename in seen:
                continue
            try:
                url = f"{API_URL}/captured_images/{quote(filename, safe='')}"
                response = requests.get(url, timeout=25, headers={"Cache-Control": "no-cache"})
                response.raise_for_status()
                if response.content:
                    trap_id = str(row.get("trap_id", "TRAP")).replace(" ", "_")
                    zf.writestr(f"{trap_id}_{filename}", response.content)
                    seen.add(filename)
                    added += 1
            except requests.RequestException:
                continue
    buffer.seek(0)
    return buffer.getvalue(), added


def display_original_image(image_data, caption, key_prefix, image_path=None):
    """Show the image at native pixel width (up to 900 px), never enlarge a small image."""
    try:
        image = Image.open(BytesIO(image_data))
        image.load()
        width, height = image.size
        display_width = min(width, 900)
        st.caption(f"Native Resolution: {width} × {height} px  |  File Size: {len(image_data):,} bytes")
        st.image(image, caption=caption, width=display_width)
        if image_path:
            filename = Path(str(image_path)).name
            st.download_button(
                "Download Original JPEG",
                data=image_data,
                file_name=filename,
                mime="image/jpeg",
                key=f"download_{key_prefix}_{filename}",
            )
        return width, height
    except Exception as error:
        st.error(f"Image display error: {error}")
        return None, None


# ---------------------------------------------------------------------------
# UI Components
# ---------------------------------------------------------------------------
def badge(level):
    lv = str(level).strip().title()
    cls = {
        "Low": "badge-low",
        "Moderate": "badge-moderate",
        "High": "badge-high",
        "Critical": "badge-critical",
        "Warning": "badge-moderate",
    }.get(lv, "badge-low")
    return f'<span class="badge {cls}">{lv}</span>'


def metric_card(label, value, detail, color="emerald", icon_name="activity", badge_html=""):
    icon_cls = f"icon-{color}"
    st.markdown(
        f"""
    <div class="metric-card">
      <div class="metric-top">
        <div class="metric-label">{label}</div>
        <div class="icon-box {icon_cls}">{icon_svg(icon_name)}</div>
      </div>
      <div class="metric-value">{value}{badge_html}</div>
      <div class="metric-detail">{detail}</div>
    </div>
    """,
        unsafe_allow_html=True,
    )


def render_topbar(title, subtitle):
    st.markdown(
        f"""
    <div class="topbar">
      <div>
        <div class="topbar-title">{title}</div>
        <div class="topbar-sub">{subtitle}</div>
      </div>
      <div class="topbar-pill">{icon_svg("map_pin")} Brgy. Wawa, Lumban, Laguna</div>
    </div>
    """,
        unsafe_allow_html=True,
    )


def style_plotly_fig(fig, height=340, y_title=""):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=16, t=18, b=10),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#334155", size=12),
        xaxis=dict(showgrid=False, linecolor="#e2e8f0", tickfont=dict(color="#64748b")),
        yaxis=dict(showgrid=True, gridcolor="#f1f5f9", title=y_title, zeroline=False, tickfont=dict(color="#64748b")),
        hovermode="x unified",
    )
    return fig


# ---------------------------------------------------------------------------
# Fetch Data
# ---------------------------------------------------------------------------
summary = get(
    "/api/summary",
    {
        "total_moths": 0,
        "infestation_status": "Low",
        "last_capture": None,
        "active_traps": 0,
        "total_traps": 0,
        "avg_battery": 0,
        "unacknowledged_alerts": 0,
        "uptime_hours": 0,
    },
)
captures = get("/api/captures?limit=1000", [])
traps = get("/api/traps", [])
alerts = get("/api/alerts", [])
settings = get(
    "/api/settings",
    {
        "threshold": 50,
        "high_multiplier": 1.5,
        "critical_multiplier": 2.0,
    },
)

if not isinstance(captures, list):
    captures = []
if not isinstance(traps, list):
    traps = []
if not isinstance(alerts, list):
    alerts = []

# ---------------------------------------------------------------------------
# Sidebar Navigation
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        f"""
    <div class="brand-box">
      <div class="brand-icon">{icon_svg("logo")}</div>
      <div>
        <div class="brand-name">EFSB Monitor</div>
        <div class="brand-sub">Pheromone Trap Network</div>
      </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "System Utilization",
            "Trap Performance",
            "Threat Alerts",
            "Image Feed",
            "Infestation Trends",
            "Data Logging",
            "Settings",
        ],
        label_visibility="collapsed",
    )

    st.divider()
    st.markdown(
        '<div style="font-size:11px;text-transform:uppercase;letter-spacing:.6px;color:#64748b;font-weight:700;margin-bottom:6px;">Network Status</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="sidebar-status"><span class="pulse-dot"></span> Operational</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div style="font-size:12px;color:#94a3b8;margin-top:12px;">Brgy. Wawa, Lumban, Laguna</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
if page == "Dashboard":
    render_topbar("EFSB Monitoring System", "Real-time field telemetry, moth detection, and infestation alerts")
    st.markdown(
        '<div class="page-title">System Overview</div><div class="page-sub">Live health of deployed traps and pest population activity</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Total Moths Detected", f'{int(summary.get("total_moths", 0)):,}', "Cumulative across all traps", "emerald", "bug")
    with c2:
        status = str(summary.get("infestation_status", "Low"))
        color_map = {"Low": "emerald", "Moderate": "amber", "High": "amber", "Critical": "rose"}
        metric_card("Infestation Status", status, "Current field threat level", color_map.get(status.title(), "emerald"), "shield", badge(status))
    with c3:
        last = "No data" if not summary.get("last_capture") else str(summary["last_capture"]).replace("T", " ")[:19]
        metric_card("Last Capture", last, "Latest image received", "sky", "clock")
    with c4:
        metric_card("System Uptime", f'{float(summary.get("uptime_hours", 0) or 0):.1f} h', "Continuous monitoring", "sky", "zap")

    st.write("")
    chart_col, alert_col = st.columns([1.45, 1])

    with chart_col:
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("trend") + '<div class="panel-title">Recent Moth Activity</div></div><div class="panel-sub">Daily detection totals from uploaded captures</div>',
            unsafe_allow_html=True,
        )
        if captures:
            df = pd.DataFrame(captures)
            df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce")
            df = df.dropna(subset=["captured_at"])
            if not df.empty:
                daily = df.groupby(df["captured_at"].dt.date)["moth_count"].sum().reset_index()
                fig = px.area(daily, x="captured_at", y="moth_count", markers=True)
                fig.update_traces(line_color="#10b981", fillcolor="rgba(16, 185, 129, 0.14)", line_width=2.5, marker=dict(size=6, color="#059669"))
                st.plotly_chart(style_plotly_fig(fig, height=270, y_title="Moths"), use_container_width=True)
            else:
                st.info("No timestamped capture records yet.")
        else:
            st.info("No capture data available yet.")
        st.markdown("</div>", unsafe_allow_html=True)

    with alert_col:
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("alert") + '<div class="panel-title">Recent Alerts</div></div><div class="panel-sub">Latest events requiring attention</div>',
            unsafe_allow_html=True,
        )
        if alerts:
            for alert in alerts[:4]:
                sev = str(alert.get("severity", "warning")).title()
                sev_cls = "critical" if sev == "Critical" else ""
                st.markdown(
                    f"""
                <div class="alert-item {sev_cls}">
                  <div class="alert-head">
                    <span class="alert-trap">{alert.get("trap_id", "Unknown")}</span>
                    {badge(sev)}
                  </div>
                  <div class="alert-msg">{alert.get("message", "")}</div>
                  <div class="alert-time">{str(alert.get("created_at", "")).replace("T", " ")[:19]}</div>
                </div>
                """,
                    unsafe_allow_html=True,
                )
        else:
            st.info("No alerts recorded yet.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    net_col, bat_col = st.columns([1, 1.45])
    with net_col:
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("radio") + '<div class="panel-title">Trap Network Summary</div></div><div class="panel-sub">Operational overview of deployed units</div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            f"""
        <div class="stat-row"><span class="stat-key">Active Traps</span><span class="stat-val">{summary.get('active_traps', 0)} / {summary.get('total_traps', 0)}</span></div>
        <div class="stat-row"><span class="stat-key">Average Battery</span><span class="stat-val">{float(summary.get('avg_battery', 0) or 0):.0f}%</span></div>
        <div class="stat-row"><span class="stat-key">Unacknowledged Alerts</span><span class="stat-val">{summary.get('unacknowledged_alerts', 0)}</span></div>
        <div class="stat-row"><span class="stat-key">Capture Records</span><span class="stat-val">{len(captures):,}</span></div>
        <div class="stat-row"><span class="stat-key">Power Source</span><span class="stat-val">Solar ESP32-CAM</span></div>
        """,
            unsafe_allow_html=True,
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with bat_col:
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("battery") + '<div class="panel-title">Trap Battery Levels</div></div><div class="panel-sub">Current charge across monitoring units</div>',
            unsafe_allow_html=True,
        )
        if traps:
            tdf = pd.DataFrame(traps)
            tdf["battery"] = pd.to_numeric(tdf.get("battery", 0), errors="coerce").fillna(0)
            tdf["trap_id"] = tdf.get("trap_id", "Unknown").astype(str)
            fig_b = px.bar(
                tdf,
                x="trap_id",
                y="battery",
                color="battery",
                color_continuous_scale=["#e11d48", "#d97706", "#10b981"],
                range_color=[0, 100],
                text=tdf["battery"].round(0).astype(int).astype(str) + "%",
            )
            fig_b.update_traces(textposition="outside")
            fig_b.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_plotly_fig(fig_b, height=230, y_title="Battery %"), use_container_width=True)
        else:
            st.info("No traps registered yet.")
        st.markdown("</div>", unsafe_allow_html=True)


elif page == "System Utilization":
    render_topbar("System Utilization", "Network uptime, power health, and record volume")
    active = float(summary.get("active_traps", 0) or 0)
    total = float(summary.get("total_traps", 0) or 0)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Trap Availability", f"{(active / total * 100 if total else 0):.0f}%", "Units currently online", "emerald", "check")
    with c2:
        metric_card("Battery Health", f'{float(summary.get("avg_battery", 0) or 0):.0f}%', "Average across traps", "sky", "battery")
    with c3:
        metric_card("Capture Records", f"{len(captures):,}", "Stored monitoring events", "emerald", "database")
    with c4:
        metric_card("Alerts Generated", f"{len(alerts):,}", "From threshold rules", "rose", "alert")

    st.write("")
    st.markdown(
        '<div class="panel"><div class="panel-header">' + icon_svg("radio") + '<div class="panel-title">Deployed Trap Units</div></div><div class="panel-sub">Battery and online status by unit</div>',
        unsafe_allow_html=True,
    )
    if traps:
        df = pd.DataFrame(traps)
        wanted = ["trap_id", "name", "status", "battery", "last_seen"]
        for col in wanted:
            if col not in df.columns:
                df[col] = ""
        show = df[wanted].copy()
        show["battery"] = pd.to_numeric(show["battery"], errors="coerce").fillna(0).round(0).astype(int).astype(str) + "%"
        st.dataframe(show, use_container_width=True, hide_index=True)
    else:
        st.info("No traps registered.")
    st.markdown("</div>", unsafe_allow_html=True)


elif page == "Trap Performance":
    render_topbar("Trap Performance", "Per-unit capture volume and detection averages")
    if traps:
        selected = st.selectbox("Select Trap Unit", [t.get("trap_id", "Unknown") for t in traps])
        rows = [x for x in captures if x.get("trap_id") == selected]
        total_moths = sum(int(x.get("moth_count", 0) or 0) for x in rows)
        average = total_moths / len(rows) if rows else 0
        selected_trap = next((t for t in traps if t.get("trap_id") == selected), {})

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            metric_card("Moths Detected", f"{total_moths:,}", "Selected trap total", "emerald", "bug")
        with c2:
            metric_card("Captures", f"{len(rows):,}", "Images received", "sky", "camera")
        with c3:
            metric_card("Avg / Capture", f"{average:.1f}", "Detection average", "amber", "activity")
        with c4:
            metric_card("Battery", f'{float(selected_trap.get("battery", 0) or 0):.0f}%', "Current charge level", "sky", "battery")

        st.write("")
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("trend") + f'<div class="panel-title">Detection History — {selected}</div></div><div class="panel-sub">Daily moth counts for this monitoring unit</div>',
            unsafe_allow_html=True,
        )
        if rows:
            df = pd.DataFrame(rows)
            df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce")
            df = df.dropna(subset=["captured_at"])
            if not df.empty:
                daily = df.groupby(df["captured_at"].dt.date)["moth_count"].sum().reset_index()
                fig = px.area(daily, x="captured_at", y="moth_count", markers=True)
                fig.update_traces(line_color="#0284c7", fillcolor="rgba(2, 132, 199, 0.14)", line_width=2.5)
                st.plotly_chart(style_plotly_fig(fig, height=340, y_title="Moths"), use_container_width=True)
        else:
            st.info("No captures recorded for this trap yet.")
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.info("Register a trap first.")


elif page == "Threat Alerts":
    render_topbar("Threat Alerts", "Infestation alerts triggered by moth-count thresholds")
    total_alerts = len(alerts)
    unack = sum(1 for item in alerts if not item.get("acknowledged"))
    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card("Total Alerts", total_alerts, "All generated alerts", "rose", "alert")
    with c2:
        metric_card("Unacknowledged", unack, "Require attention", "amber", "clock")
    with c3:
        metric_card("Acknowledged", total_alerts - unack, "Reviewed by team", "emerald", "check")

    st.write("")
    if not alerts:
        st.info("No alerts recorded.")
    for alert in alerts:
        with st.container(border=True):
            x, y = st.columns([5, 1])
            with x:
                st.markdown(f"**{alert.get('trap_id', 'Unknown')}** — {alert.get('message', '')}")
                st.caption(str(alert.get("created_at", "")).replace("T", " ")[:19])
            with y:
                st.markdown(badge(str(alert.get("severity", "warning")).title()), unsafe_allow_html=True)
                if not alert.get("acknowledged") and st.button("Acknowledge", key=f"a{alert.get('id')}"):
                    if put(f"/api/alerts/{alert['id']}/ack"):
                        st.success("Alert acknowledged.")
                        st.rerun()


elif page == "Image Feed":
    render_topbar("CCTV Trap Feed", "Original uncompressed camera captures and moth analysis")
    trap_options = ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")})
    filter_col, zip_col = st.columns([2, 1])
    with filter_col:
        trap = st.selectbox("Select Trap Unit", trap_options)
    rows = [item for item in captures if trap == "All Traps" or item.get("trap_id") == trap]

    with zip_col:
        st.write("")
        st.write("")
        if rows:
            if st.button(f"Prepare ZIP of All Images ({len(rows)})", use_container_width=True):
                with st.spinner("Bundling original images into ZIP..."):
                    zip_bytes, count = build_images_zip(rows)
                    st.session_state["zip_data"] = zip_bytes
                    st.session_state["zip_count"] = count
                    st.session_state["zip_trap"] = trap

            if st.session_state.get("zip_data") and st.session_state.get("zip_trap") == trap:
                if st.session_state.get("zip_count", 0) > 0:
                    safe_name = trap.lower().replace(" ", "_")
                    st.download_button(
                        f"Download ZIP ({st.session_state['zip_count']} images)",
                        data=st.session_state["zip_data"],
                        file_name=f"efsb_images_{safe_name}.zip",
                        mime="application/zip",
                        use_container_width=True,
                        key=f"download_all_zip_{safe_name}",
                    )
                else:
                    st.warning("No images could be downloaded for the ZIP.")

    if rows:
        latest = rows[0]
        st.markdown(
            '<div class="panel"><div class="panel-header">' + icon_svg("camera") + '<div class="panel-title">Latest Captured Image</div></div><div class="panel-sub">Retrieved from /captured_images/ at native resolution</div>',
            unsafe_allow_html=True,
        )
        col_image, col_details = st.columns([2, 1])
        with col_image:
            image_data = get_image_bytes(latest.get("image_path"))
            if image_data:
                caption = f"{latest.get('trap_id')} — {str(latest.get('captured_at', '')).replace('T', ' ')[:19]}"
                display_original_image(image_data, caption, "latest", latest.get("image_path"))
            else:
                st.warning("The API did not return this original image.")
                st.caption(f"Image path: {latest.get('image_path', 'not provided')}")
        with col_details:
            st.metric("Detected Moths", int(latest.get("moth_count", 0) or 0))
            st.markdown("**Infestation Level:** " + badge(latest.get("infestation_level", "Low")), unsafe_allow_html=True)
            st.write("")
            st.write(f"**Confidence:** {float(latest.get('confidence', 0) or 0):.2%}")
            st.write(f"**Processing Mode:** {latest.get('processing_mode', 'Unknown')}")
        st.markdown("</div>", unsafe_allow_html=True)

        st.write("")
        st.markdown("#### Historical Archives")
        history = rows[1:20]
        if not history:
            st.info("No older captures available yet.")
        for index, row in enumerate(history):
            with st.container(border=True):
                img_col, info_col = st.columns([2, 1])
                with img_col:
                    image_data = get_image_bytes(row.get("image_path"))
                    if image_data:
                        display_original_image(
                            image_data,
                            f"{row.get('trap_id', 'Unknown')} — {str(row.get('captured_at', '')).replace('T', ' ')[:19]}",
                            f"history_{index}",
                            row.get("image_path"),
                        )
                    else:
                        st.info(f"Image unavailable: {row.get('image_path', 'unknown filename')}")
                with info_col:
                    st.markdown(f"**{row.get('trap_id', 'Unknown trap')}**")
                    st.metric("Moth Count", int(row.get("moth_count", 0) or 0))
                    st.markdown(badge(row.get("infestation_level", "Low")), unsafe_allow_html=True)
                    st.write(f"Confidence: **{float(row.get('confidence', 0) or 0):.2%}**")
                    st.caption(str(row.get("captured_at", "")).replace("T", " ")[:19])
    else:
        st.info("No captures available yet. Waiting for the first image upload.")


elif page == "Infestation Trends":
    render_topbar("Infestation Trends", "Analyze EFSB population patterns against alert thresholds")
    f1, f2 = st.columns(2)
    with f1:
        trap = st.selectbox("Trap", ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")}))
    with f2:
        days = st.selectbox("Time Range", [7, 30, 90], format_func=lambda v: f"Last {v} Days")

    rows = [item for item in captures if trap == "All Traps" or item.get("trap_id") == trap]
    st.markdown(
        '<div class="panel"><div class="panel-header">' + icon_svg("trend") + '<div class="panel-title">Population Trend & Thresholds</div></div><div class="panel-sub">Dashed lines indicate Moderate, High, and Critical alert levels</div>',
        unsafe_allow_html=True,
    )
    if rows:
        df = pd.DataFrame(rows)
        df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce", utc=True)
        df = df.dropna(subset=["captured_at"])
        df = df[df["captured_at"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)]
        if not df.empty:
            daily = df.groupby(df["captured_at"].dt.date)["moth_count"].sum().reset_index()
            fig = px.area(daily, x="captured_at", y="moth_count", markers=True)
            fig.update_traces(line_color="#10b981", fillcolor="rgba(16, 185, 129, 0.14)", line_width=2.5)
            thresh = float(settings.get("threshold", 50))
            fig.add_hline(y=thresh, line_dash="dash", line_color="#d97706", annotation_text="Moderate")
            fig.add_hline(y=thresh * float(settings.get("high_multiplier", 1.5)), line_dash="dash", line_color="#ea580c", annotation_text="High")
            fig.add_hline(y=thresh * float(settings.get("critical_multiplier", 2.0)), line_dash="dash", line_color="#e11d48", annotation_text="Critical")
            st.plotly_chart(style_plotly_fig(fig, height=410, y_title="Moths Detected"), use_container_width=True)
        else:
            st.info("No data for this period.")
    else:
        st.info("No capture data available.")
    st.markdown("</div>", unsafe_allow_html=True)


elif page == "Data Logging":
    render_topbar("Data Logging", "Searchable archive of capture events and detection metrics")
    c1, c2 = st.columns([2, 1])
    with c1:
        query = st.text_input("Search trap, date, or record")
    with c2:
        trap = st.selectbox("Filter by Trap", ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")}))
    rows = captures
    if query:
        rows = [row for row in rows if query.lower() in str(row).lower()]
    if trap != "All Traps":
        rows = [row for row in rows if row.get("trap_id") == trap]
    df = pd.DataFrame(rows)
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Export CSV", df.to_csv(index=False), "efsb_capture_records.csv", "text/csv")
    else:
        st.info("No records found.")


elif page == "Settings":
    render_topbar("Settings", "Configure alert thresholds and view deployment details")
    st.markdown(
        '<div class="panel"><div class="panel-header">' + icon_svg("alert") + '<div class="panel-title">Alert Threshold Configuration</div></div><div class="panel-sub">Thresholds determine when infestation alerts are raised</div>',
        unsafe_allow_html=True,
    )
    threshold = st.number_input("Base Moth Count Threshold", 1, 10000, int(settings.get("threshold", 50)))
    c1, c2, c3 = st.columns(3)
    with c1:
        metric_card("Moderate", threshold, "moths or more", "amber", "alert")
    with c2:
        metric_card("High", int(threshold * 1.5), "moths or more", "amber", "alert")
    with c3:
        metric_card("Critical", int(threshold * 2), "moths or more", "rose", "alert")
    st.write("")
    if st.button("Save Settings", type="primary"):
        try:
            response = requests.post(
                API_URL + "/api/settings",
                data={
                    "threshold": int(threshold),
                    "high_multiplier": 1.5,
                    "critical_multiplier": 2.0,
                },
                timeout=10,
            )
            response.raise_for_status()
            st.success("Settings saved successfully.")
            st.rerun()
        except requests.RequestException as error:
            st.error(f"Could not save settings: {error}")
    st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    st.markdown(
        '<div class="panel"><div class="panel-header">' + icon_svg("database") + '<div class="panel-title">System Information</div></div><div class="panel-sub">Field deployment specifications</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
    <div class="stat-row"><span class="stat-key">Monitoring Period</span><span class="stat-val">Continuous (ESP32-CAM interval)</span></div>
    <div class="stat-row"><span class="stat-key">Deployment Location</span><span class="stat-val">Brgy. Wawa, Lumban, Laguna</span></div>
    <div class="stat-row"><span class="stat-key">Power Source</span><span class="stat-val">Solar-powered ESP32-CAM</span></div>
    <div class="stat-row"><span class="stat-key">Monitoring Method</span><span class="stat-val">Pheromone-baited trap + image detection</span></div>
    """,
        unsafe_allow_html=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)
