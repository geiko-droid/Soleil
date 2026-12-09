import os
from pathlib import Path
from io import BytesIO
from PIL import Image
from urllib.parse import quote

import pandas as pd
import requests
import streamlit as st
import plotly.express as px

st.set_page_config(
    page_title="𝙀𝙁𝙎𝘽 𝙈𝙤𝙣𝙞𝙩𝙤𝙧𝙞𝙣𝙜 𝙎𝙮𝙨𝙩𝙚𝙢",
    page_icon="🦋",
    layout="wide",
)

BASE = Path(__file__).resolve().parent.parent
API_URL = st.sidebar.text_input(
    "API URL",
    os.getenv("API_URL", "https://soleil-7rud.onrender.com"),
).rstrip("/")

st.markdown("""
<style>
:root {
  --navy:#111827; --navy2:#1f2937; --page:#f6f7f9; --text:#172033;
  --muted:#667085; --line:#e4e7ec; --green:#1f9d55; --blue:#078fa8;
  --amber:#e5a11a; --red:#d92d20;
}
.stApp { background:var(--page); color:var(--text); font-family:Inter,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }
.block-container { padding:0 2rem 2rem; max-width:1600px; }
[data-testid="stSidebar"] { background:var(--navy); border-right:1px solid #293241; }
[data-testid="stSidebar"] * { color:#e8edf5; }
[data-testid="stSidebar"] .stRadio label { padding:10px 12px; border-radius:8px; margin:2px 0; font-size:13px; font-weight:600; }
[data-testid="stSidebar"] .stRadio label:hover { background:#1f2937; }
.header { background:#fff; margin:0 -2rem 1.5rem; padding:16px 26px 15px; border-bottom:1px solid var(--line); display:flex; align-items:center; }
.header-title { font-size:22px; font-weight:800; margin:0; letter-spacing:-.3px; }
.header-sub { color:var(--muted); font-size:12px; margin-top:2px; }
.title { font-size:27px; font-weight:800; margin-top:8px; letter-spacing:-.5px; }
.sub { color:var(--muted); font-size:14px; margin-bottom:20px; }
.card { background:#fff; border:1px solid var(--line); border-radius:13px; padding:17px 20px; min-height:145px; box-shadow:0 1px 2px rgba(16,24,40,.035); }
.card.green { border-left:4px solid var(--green); }
.card.yellow { border-left:4px solid var(--amber); }
.card.cyan { border-left:4px solid var(--blue); }
.card.red { border-left:4px solid var(--red); }
.card-icon { float:right; width:34px; height:34px; display:flex; align-items:center; justify-content:center; border-radius:8px; font-size:18px; font-weight:700; }
.icon-green { color:#188b4a; background:#ecfdf3; }
.icon-blue { color:#087f96; background:#eaf9fc; }
.icon-yellow { color:#b27b00; background:#fff8e6; }
.icon-red { color:#c52b20; background:#fff1f0; }
.label { color:#667085; font-size:13px; font-weight:600; }
.value { color:#101828; font-size:30px; font-weight:800; margin-top:16px; line-height:1.05; }
.small { color:#667085; font-size:12px; margin-top:7px; }
.success { color:#16803a; background:#ecfdf3; border:1px solid #b7ebc6; border-radius:6px; padding:3px 8px; font-size:10px; font-weight:800; letter-spacing:.2px; }
.warning { color:#9a6700; background:#fff8e6; border:1px solid #f1d28a; border-radius:6px; padding:3px 8px; font-size:10px; font-weight:800; letter-spacing:.2px; }
.critical { color:#b42318; background:#fff1f0; border:1px solid #f3b5af; border-radius:6px; padding:3px 8px; font-size:10px; font-weight:800; letter-spacing:.2px; }
.panel { background:#fff; border:1px solid var(--line); border-radius:13px; padding:18px 20px; box-shadow:0 1px 2px rgba(16,24,40,.03); }
.panel-title { font-size:16px; font-weight:750; }
.panel-sub { color:var(--muted); font-size:12px; margin-bottom:15px; }
.kpi { background:#fff; border:1px solid var(--line); border-radius:13px; text-align:center; padding:19px 10px; box-shadow:0 1px 2px rgba(16,24,40,.03); }
.kpi-value { font-size:28px; font-weight:800; }
.kpi-label { color:var(--muted); font-size:12px; margin-top:4px; }
.alertrow { border:1px solid var(--line); border-radius:9px; padding:10px 12px; margin:7px 0; background:#fff; }
.muted { color:var(--muted); }
.stButton > button { border-radius:7px; font-weight:650; }
</style>
""", unsafe_allow_html=True)


def get(path, default=None):
    try:
        response = requests.get(API_URL + path, timeout=15)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.sidebar.warning(f"API request failed for {path}: {error}")
        return default


def post(path, data=None):
    try:
        response = requests.post(API_URL + path, data=data, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.error(f"API error: {error}")
        return None


def put(path, data=None):
    try:
        response = requests.put(API_URL + path, json=data, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as error:
        st.error(f"API error: {error}")
        return None


def get_image_bytes(filename):
    """Retrieve original image bytes from FastAPI without resizing or recompressing."""
    if not filename or Path(str(filename)).name != str(filename):
        return None
    try:
        url = f"{API_URL}/api/images/{quote(str(filename), safe='')}"
        response = requests.get(url, timeout=25, headers={"Cache-Control": "no-cache"})
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").startswith("image/"):
            return None
        return response.content or None
    except requests.RequestException as error:
        st.warning(f"Could not load original image: {error}")
        return None


def display_original_image(image_data, caption, key_prefix, filename=None):
    """Show the image at native pixel width (up to 900 px), never enlarge a small image."""
    try:
        image = Image.open(BytesIO(image_data))
        image.load()
        width, height = image.size
        display_width = min(width, 900)
        st.caption(f"Original image: {width} × {height} pixels | {len(image_data):,} bytes")
        st.image(image, caption=caption, width=display_width)
        if filename:
            st.download_button(
                "Download Original Image",
                data=image_data,
                file_name=Path(str(filename)).name,
                mime="image/jpeg",
                key=f"download_{key_prefix}_{Path(str(filename)).name}",
            )
        return width, height
    except Exception as error:
        st.error(f"Image display error: {error}")
        return None, None


def badge(level):
    cls = {
        "Low": "success",
        "Moderate": "warning",
        "High": "warning",
        "Critical": "critical",
    }.get(str(level).title(), "success")
    safe_level = str(level).upper()
    return f'<span class="{cls}">{safe_level}</span>'


def metric_card(label, value, detail, kind="green", badge_html=""):
    icons = {
        "Total Moths Detected": "🦋", "Infestation Status": "◉",
        "Last Capture": "◷", "System Uptime": "ϟ", "Active Traps": "⌁",
        "Average Battery": "▱", "Unacknowledged Alerts": "!",
        "Trap Availability": "✓", "Battery Health": "▱",
        "Capture Records": "▤", "Alerts": "!", "Moths Detected": "🦋",
        "Captures": "▧", "Avg. Moths/Capture": "⌁", "Battery": "▱",
        "Total Alerts": "!", "Unacknowledged": "!", "Acknowledged": "✓",
    }
    icon = icons.get(label, "•")
    icon_class = {
        "green": "icon-green", "cyan": "icon-blue",
        "yellow": "icon-yellow", "red": "icon-red",
    }.get(kind, "icon-blue")
    st.markdown(f"""
    <div class="card {kind}">
      <div class="card-icon {icon_class}">{icon}</div>
      <div class="label">{label}</div>
      <div class="value">{value} {badge_html}</div>
      <div class="small">{detail}</div>
    </div>
    """, unsafe_allow_html=True)


summary = get("/api/summary", {
    "total_moths": 0, "infestation_status": "Low", "last_capture": None,
    "active_traps": 0, "total_traps": 0, "avg_battery": 0,
    "unacknowledged_alerts": 0, "uptime_hours": 0,
})
captures = get("/api/captures?limit=1000", [])
traps = get("/api/traps", [])
alerts = get("/api/alerts", [])
settings = get("/api/settings", {
    "threshold": 50, "high_multiplier": 1.5, "critical_multiplier": 2,
})

# Ensure unexpected API responses do not break the dashboard.
if not isinstance(captures, list):
    captures = []
if not isinstance(traps, list):
    traps = []
if not isinstance(alerts, list):
    alerts = []

with st.sidebar:
    st.markdown("💻 EFSB Monitor")
    st.caption("Pheromone Trap Monitoring")
    page = st.radio(
        "Navigation",
        ["🏠︎ Dashboard", "🛠️ System Utilization", "📊 Trap Performance",
         "⚠️ Threat Alerts", "📸 Image Feed", "📈 Infestation Trends",
         "📝 Data Logging", "⚙️ Settings"],
    )
    st.divider()
    st.markdown("**Monitoring Site**")
    st.caption("Brgy. Wawa, Lumban, Laguna")
    st.markdown("**Status**")
    st.success("Operational")
    st.divider()


if page == "🏠︎ Dashboard":
    st.markdown("""
    <div class="header">
      <div class="header-title">EFSB Monitoring System</div>
      <div class="header-sub">Real-time 24/7 monitoring and infestation alerts</div>
    </div>
    <div class="title">System Overview</div>
    <div class="sub">Real-time trap health, moth activity, and field monitoring metrics</div>
    """, unsafe_allow_html=True)

    a, b, c, d = st.columns(4)
    with a:
        metric_card("Total Moths Detected", summary.get("total_moths", 0), "From all active traps", "green")
    with b:
        status = summary.get("infestation_status", "Low")
        metric_card("Infestation Status", status, "Current threat level", "green", badge(status))
    with c:
        last = "No data" if not summary.get("last_capture") else str(summary["last_capture"]).replace("T", " ")[:19]
        metric_card("Last Capture", last, "Latest image received", "cyan")
    with d:
        metric_card("System Uptime", f'{float(summary.get("uptime_hours", 0) or 0):.1f} h', "Continuous monitoring", "cyan")

    st.write("")
    left, right = st.columns(2)
    with left:
        st.markdown('<div class="panel"><div class="panel-title">✓ Trap Network Status</div><div class="panel-sub">Health of deployed monitoring units</div>', unsafe_allow_html=True)
        st.write(f"**Active Traps** {summary.get('active_traps', 0)} / {summary.get('total_traps', 0)} 🟢")
        st.write(f"**Average Battery** {float(summary.get('avg_battery', 0) or 0):.0f}% 🟢")
        st.write(f"**Solar-Powered Units** {summary.get('total_traps', 0)} ☀️")
        st.write("**Data Refresh** Every 30 seconds")
        st.markdown("</div>", unsafe_allow_html=True)
    with right:
        st.markdown('<div class="panel"><div class="panel-title">⚠ Recent Alerts</div><div class="panel-sub">Latest infestation events requiring attention</div>', unsafe_allow_html=True)
        for alert in alerts[:4]:
            severity = str(alert.get("severity", "warning")).title()
            st.markdown(
                f'<div class="alertrow"><b>{alert.get("trap_id", "Unknown")}</b> — '
                f'{alert.get("message", "")}<br><span class="muted">'
                f'{str(alert.get("created_at", "")).replace("T", " ")[:19]}</span> &nbsp; '
                f'{badge(severity)}</div>',
                unsafe_allow_html=True,
            )
        if not alerts:
            st.info("No alerts recorded yet.")
        st.markdown("</div>", unsafe_allow_html=True)

    st.write("")
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f'<div class="kpi"><div class="kpi-value" style="color:#20a34a">{summary.get("active_traps", 0)}</div><div class="kpi-label">Active Traps</div></div>', unsafe_allow_html=True)
    with k2:
        st.markdown(f'<div class="kpi"><div class="kpi-value" style="color:#e4a51c">{summary.get("unacknowledged_alerts", 0)}</div><div class="kpi-label">Active Alerts</div></div>', unsafe_allow_html=True)
    with k3:
        st.markdown(f'<div class="kpi"><div class="kpi-value">{len(captures):,}</div><div class="kpi-label">Capture Records</div></div>', unsafe_allow_html=True)


elif page == "🛠️ System Utilization":
    st.markdown('<div class="title">System Utilization</div><div class="sub">Monitoring performance of the EFSB trap network</div>', unsafe_allow_html=True)
    active = float(summary.get("active_traps", 0) or 0)
    total = float(summary.get("total_traps", 0) or 0)
    a, b, c, d = st.columns(4)
    with a:
        metric_card("Trap Availability", f'{(active / total * 100 if total else 0):.0f}%', "Units currently online", "green")
    with b:
        metric_card("Battery Health", f'{float(summary.get("avg_battery", 0) or 0):.0f}%', "Average across traps", "cyan")
    with c:
        metric_card("Capture Records", f'{len(captures):,}', "Stored monitoring events", "green")
    with d:
        metric_card("Alerts", f'{len(alerts):,}', "Generated by threshold rules", "red")
    st.write("")
    st.markdown('<div class="panel"><div class="panel-title">Trap Utilization</div><div class="panel-sub">Battery and activity status by monitoring unit</div>', unsafe_allow_html=True)
    if traps:
        df = pd.DataFrame(traps)
        wanted = ["trap_id", "name", "status", "battery", "last_seen"]
        for column in wanted:
            if column not in df.columns:
                df[column] = ""
        show = df[wanted].copy()
        show["battery"] = pd.to_numeric(show["battery"], errors="coerce").fillna(0).round(0).astype(int).astype(str) + "%"
        st.dataframe(show, use_container_width=True, hide_index=True)
    else:
        st.info("No traps registered.")
    st.markdown("</div>", unsafe_allow_html=True)


elif page == "📊 Trap Performance":
    st.markdown('<div class="title">Trap Performance</div><div class="sub">Hardware and capture performance of deployed units</div>', unsafe_allow_html=True)
    if traps:
        selected = st.selectbox("Select Trap", [t.get("trap_id", "Unknown") for t in traps])
        rows = [x for x in captures if x.get("trap_id") == selected]
        total_moths = sum(int(x.get("moth_count", 0) or 0) for x in rows)
        average = total_moths / len(rows) if rows else 0
        a, b, c, d = st.columns(4)
        with a:
            metric_card("Moths Detected", total_moths, "Selected trap", "green")
        with b:
            metric_card("Captures", len(rows), "Images received", "cyan")
        with c:
            metric_card("Avg. Moths/Capture", f"{average:.1f}", "Detection average", "yellow")
        with d:
            selected_trap = next((t for t in traps if t.get("trap_id") == selected), {})
            metric_card("Battery", f'{float(selected_trap.get("battery", 0) or 0):.0f}%', "Current battery level", "cyan")
        if rows:
            df = pd.DataFrame(rows)
            df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce")
            df = df.dropna(subset=["captured_at"])
            if not df.empty:
                daily = df.groupby(df["captured_at"].dt.date)["moth_count"].sum().reset_index()
                fig = px.line(daily, x="captured_at", y="moth_count", markers=True)
                fig.update_layout(height=360, xaxis_title="", yaxis_title="Moths")
                st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Register a trap first.")


elif page == "⚠️ Threat Alerts":
    st.markdown('<div class="title">Threat Alerts</div><div class="sub">Infestation alerts generated from moth-count thresholds</div>', unsafe_allow_html=True)
    total_alerts = len(alerts)
    unacknowledged = sum(1 for item in alerts if not item.get("acknowledged"))
    a, b, c = st.columns(3)
    with a:
        metric_card("Total Alerts", total_alerts, "All generated alerts", "red")
    with b:
        metric_card("Unacknowledged", unacknowledged, "Require attention", "red")
    with c:
        metric_card("Acknowledged", total_alerts - unacknowledged, "Acknowledged alerts", "green")
    st.write("")
    for alert in alerts:
        with st.container(border=True):
            x, y = st.columns([5, 1])
            with x:
                st.write(f"**{alert.get('trap_id', 'Unknown')}** — {alert.get('message', '')}")
                st.caption(str(alert.get("created_at", "")).replace("T", " ")[:19])
            with y:
                st.markdown(badge(str(alert.get("severity", "warning")).title()), unsafe_allow_html=True)
                if not alert.get("acknowledged") and st.button("Acknowledge", key=f"a{alert.get('id')}"):
                    result = put(f"/api/alerts/{alert['id']}/ack")
                    if result:
                        st.success("Alert acknowledged.")
                        st.rerun()


elif page == "📸 Image Feed":
    st.markdown('<div class="title">CCTV Trap Feed</div><div class="sub">Original camera images and moth analysis received by the API server</div>', unsafe_allow_html=True)
    trap_options = ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")})
    trap = st.selectbox("Select Trap Unit", trap_options)
    rows = [item for item in captures if trap == "All Traps" or item.get("trap_id") == trap]

    if rows:
        latest = rows[0]
        st.markdown("### 🔴 Latest Captured Image")
        col_image, col_details = st.columns([2, 1])
        with col_image:
            image_data = get_image_bytes(latest.get("image_path"))
            if image_data:
                caption = (
                    f"Latest Capture — {latest.get('trap_id')} "
                    f"({str(latest.get('captured_at', '')).replace('T', ' ')[:19]})"
                )
                actual_width, actual_height = display_original_image(
                    image_data,
                    caption,
                    "latest",
                    latest.get("image_path"),
                )
                # Compare saved-file dimensions with API capture metadata.
                saved_width = int(latest.get("image_width") or 0)
                saved_height = int(latest.get("image_height") or 0)
                if saved_width and saved_height and actual_width and actual_height:
                    if (saved_width, saved_height) != (actual_width, actual_height):
                        st.warning("Image metadata does not match the saved image dimensions. Check the API deployment.")
            else:
                st.warning(
                    "The API did not return this original image. Check the API image endpoint "
                    "and the captured_images directory."
                )
                st.caption(f"Filename: {latest.get('image_path', 'not provided')}")
        with col_details:
            st.metric("Detected Moths", int(latest.get("moth_count", 0) or 0))
            st.markdown("**Infestation Status:** " + badge(latest.get("infestation_level", "Low")), unsafe_allow_html=True)
            st.write("**Detection confidence:**", f'{float(latest.get("confidence", 0) or 0):.2%}')
            st.write("**Processing mode:**", latest.get("processing_mode", "Unknown"))
            width = int(latest.get("image_width") or 0)
            height = int(latest.get("image_height") or 0)
            if width and height:
                st.write("**API received:**", f"{width} × {height} pixels")
            size = int(latest.get("image_size_bytes") or 0)
            if size:
                st.write("**Original file size:**", f"{size:,} bytes")
            st.caption("The dashboard retrieves and displays the original saved JPEG without resizing it.")
        st.divider()
        st.markdown("### 🗂️ Historical Archives")
        history = rows[1:20]
        if not history:
            st.info("No older captures are available yet.")
        for index, row in enumerate(history):
            with st.container(border=True):
                image_col, info_col = st.columns([2, 1])
                with image_col:
                    image_data = get_image_bytes(row.get("image_path"))
                    if image_data:
                        display_original_image(
                            image_data,
                            f"{row.get('trap_id', 'Unknown trap')} — {str(row.get('captured_at', '')).replace('T', ' ')[:19]}",
                            f"history_{index}",
                            row.get("image_path"),
                        )
                    else:
                        st.info(f"Image unavailable: {row.get('image_path', 'unknown filename')}")
                with info_col:
                    st.subheader(row.get("trap_id", "Unknown trap"))
                    st.metric("Moth Count", int(row.get("moth_count", 0) or 0))
                    st.write("Infestation:", row.get("infestation_level", "Unknown"))
                    st.write("Confidence:", f'{float(row.get("confidence", 0) or 0):.2%}')
                    if row.get("image_width") and row.get("image_height"):
                        st.write("Resolution:", f"{row['image_width']} × {row['image_height']}")
                    st.caption(str(row.get("captured_at", "")).replace("T", " ")[:19])
    else:
        st.info("No captures available yet. Waiting for the first image upload.")


elif page == "📈 Infestation Trends":
    st.markdown('<div class="title">Infestation Trends</div><div class="sub">Analyze EFSB population patterns over time</div>', unsafe_allow_html=True)
    trap = st.selectbox("Trap", ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")}))
    days = st.selectbox("Time Range", [7, 30, 90], format_func=lambda value: f"Last {value} Days")
    rows = [item for item in captures if trap == "All Traps" or item.get("trap_id") == trap]
    if rows:
        df = pd.DataFrame(rows)
        df["captured_at"] = pd.to_datetime(df["captured_at"], errors="coerce", utc=True)
        df = df.dropna(subset=["captured_at"])
        df = df[df["captured_at"] >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)]
        if not df.empty:
            daily = df.groupby(df["captured_at"].dt.date)["moth_count"].sum().reset_index()
            fig = px.line(daily, x="captured_at", y="moth_count", markers=True)
            fig.update_layout(height=430, xaxis_title="", yaxis_title="Moths Detected")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data for this period.")
    else:
        st.info("No capture data available.")


elif page == "📝 Data Logging":
    st.markdown('<div class="title">Data Logging</div><div class="sub">Complete record of capture events and detection metrics</div>', unsafe_allow_html=True)
    query = st.text_input("Search trap, date, or record")
    trap = st.selectbox("Trap", ["All Traps"] + sorted({str(t.get("trap_id")) for t in traps if t.get("trap_id")}))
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


elif page == "⚙️ Settings":
    st.markdown('<div class="title">Settings</div><div class="sub">Configure thresholds and system parameters</div>', unsafe_allow_html=True)
    st.markdown('<div class="panel"><div class="panel-title">Alert Threshold Configuration</div><div class="panel-sub">Thresholds determine when the dashboard raises infestation alerts</div>', unsafe_allow_html=True)
    threshold = st.number_input("Moth Count Threshold", 1, 10000, int(settings.get("threshold", 50)))
    a, b, c = st.columns(3)
    with a:
        metric_card("Moderate", threshold, "moths or more", "yellow")
    with b:
        metric_card("High", int(threshold * 1.5), "moths or more", "yellow")
    with c:
        metric_card("Critical", int(threshold * 2), "moths or more", "red")
    if st.button("Save Settings", type="primary"):
        try:
            response = requests.post(
                API_URL + "/api/settings",
                json={"threshold": int(threshold), "high_multiplier": 1.5, "critical_multiplier": 2.0},
                timeout=10,
            )
            response.raise_for_status()
            st.success("Settings saved successfully.")
            st.rerun()
        except requests.RequestException as error:
            st.error(f"Could not save settings: {error}")
    st.markdown("</div>", unsafe_allow_html=True)
    st.write("")
    st.markdown('<div class="panel"><div class="panel-title">System Information</div><div class="panel-sub">EFSB field monitoring deployment information</div>', unsafe_allow_html=True)
    st.write("**Monitoring Period:** Continuous monitoring (capture interval depends on ESP32-CAM code)")
    st.write("**Deployment Location:** Brgy. Wawa, Lumban, Laguna")
    st.write("**Data Refresh Rate:** Depends on the ESP32-CAM schedule")
    st.write("**Power:** Solar-powered ESP32-CAM")
    st.write("**Monitoring Method:** Pheromone-baited trap + image-based detection")
    st.markdown("</div>", unsafe_allow_html=True)
