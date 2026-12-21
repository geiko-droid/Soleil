import requests
import streamlit as st

API_BASE = "https://soleil-7rud.onrender.com"

st.set_page_config(page_title="EFSB Monitoring System", layout="wide")

st.sidebar.title("EFSB Monitor")
st.sidebar.caption("Brgy. Wawa, Lumban, Laguna")

page = st.sidebar.radio(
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
)

trap_filter = st.sidebar.selectbox("Select Trap Unit", ["All Traps", "TRAP_01", "TRAP_02"])


def fetch_captures(limit: int = 50):
    params = {"limit": limit}
    if trap_filter != "All Traps":
        params["trap_id"] = trap_filter
    try:
        r = requests.get(f"{API_BASE}/api/captures", params=params, timeout=15)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return []


def fetch_settings():
    try:
        r = requests.get(f"{API_BASE}/api/settings", timeout=15)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {
        "min_confidence": 0.95,
        "moderate_threshold": 10,
        "high_threshold": 25,
        "critical_threshold": 50,
        "capture_interval_seconds": 60,
        "enable_flash": True,
    }


def fetch_image_bytes(image_url: str):
    if not image_url:
        return None
    full_url = image_url if image_url.startswith("http") else f"{API_BASE}{image_url}"
    try:
        r = requests.get(full_url, timeout=15)
        if r.status_code == 200:
            return r.content
    except Exception:
        pass
    return None


def download_all_button():
    params = {}
    if trap_filter != "All Traps":
        params["trap_id"] = trap_filter
    try:
        zip_resp = requests.get(
            f"{API_BASE}/api/captures/download-all",
            params=params,
            timeout=30,
        )
        if zip_resp.status_code == 200:
            st.download_button(
                label="Download All Images (ZIP)",
                data=zip_resp.content,
                file_name="efsb_all_captures.zip",
                mime="application/zip",
                use_container_width=False,
            )
        else:
            st.info("No saved images available to download as ZIP yet.")
    except Exception:
        st.warning("Could not reach the API to prepare the ZIP download.")


def download_single_button(capture: dict, img_bytes: bytes | None = None):
    cap_id = capture.get("id")
    raw_name = capture.get("raw_filename") or f"capture_{cap_id}.jpg"
    data = img_bytes
    if data is None and cap_id is not None:
        try:
            r = requests.get(f"{API_BASE}/api/captures/{cap_id}/download", timeout=15)
            if r.status_code == 200:
                data = r.content
        except Exception:
            data = None
    if data:
        st.download_button(
            label=f"Save {raw_name}",
            data=data,
            file_name=raw_name,
            mime="image/jpeg",
            key=f"dl_{cap_id}_{raw_name}",
        )


captures = fetch_captures(limit=50)

if page == "Dashboard":
    st.title("EFSB Monitoring System")
    st.caption("Brgy. Wawa, Lumban, Laguna — Pheromone Trap Network")
    if not captures:
        st.info("No captures available yet.")
    else:
        latest = captures[0]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Latest Moth Count", latest.get("moth_count", 0))
        c2.metric("Confidence", f"{latest.get('confidence_percent', 0.0):.2f}%")
        c3.metric("Infestation Level", latest.get("infestation_level", "Low"))
        c4.metric("Total Captures Loaded", len(captures))

elif page == "Image Feed":
    st.title("Image Feed")
    st.caption("Original camera captures and moth analysis")
    download_all_button()

    if not captures:
        st.info("No captures found.")
    else:
        latest = captures[0]
        st.subheader("Latest Captured Image")
        col_img, col_info = st.columns([2, 1])

        with col_img:
            img_path = latest.get("image_url") or latest.get("filename")
            img_bytes = fetch_image_bytes(img_path)
            if img_bytes:
                st.image(img_bytes, use_container_width=True)
                download_single_button(latest, img_bytes)
            else:
                st.warning("The API did not return this original image.")
            st.caption(f"Filename: {img_path}")

        with col_info:
            st.metric("Detected Moths", latest.get("moth_count", 0))
            st.write(f"**Infestation Level:** {latest.get('infestation_level', 'Low')}")
            st.write(f"**Confidence:** {latest.get('confidence_percent', 0.0):.2f}%")
            st.write(f"**Processing Mode:** {latest.get('processing_mode', 'unknown')}")
            st.write(f"**Captured At:** {latest.get('captured_at', '')}")

        st.divider()
        st.subheader("Historical Archives")
        for cap in captures[1:]:
            h_img, h_info = st.columns([2, 1])
            with h_img:
                path = cap.get("image_url") or cap.get("filename")
                b = fetch_image_bytes(path)
                if b:
                    st.image(b, use_container_width=True)
                    download_single_button(cap, b)
                else:
                    st.info(f"Image unavailable: {path}")
            with h_info:
                st.write(f"**{cap.get('trap_id', 'TRAP_01')}**")
                st.metric("Moth Count", cap.get("moth_count", 0))
                st.write(f"**Level:** {cap.get('infestation_level', 'Low')}")
                st.write(f"**Confidence:** {cap.get('confidence_percent', 0.0):.2f}%")
                st.caption(cap.get("captured_at", ""))
            st.divider()

elif page == "Data Logging":
    st.title("Data Logging")
    if captures:
        st.dataframe(captures, use_container_width=True)
    else:
        st.info("No records to display.")

elif page == "Settings":
    st.title("Settings")
    st.caption("ESP32-CAM Calibration & Alert Thresholds")
    s = fetch_settings()
    with st.form("settings_form"):
        min_conf = st.slider(
            "Minimum Confidence",
            min_value=0.10,
            max_value=1.00,
            value=float(s.get("min_confidence", 0.95)),
            step=0.05,
        )
        mod_t = st.number_input("Moderate Threshold", min_value=1, value=int(s.get("moderate_threshold", 10)))
        high_t = st.number_input("High Threshold", min_value=1, value=int(s.get("high_threshold", 25)))
        crit_t = st.number_input("Critical Threshold", min_value=1, value=int(s.get("critical_threshold", 50)))
        interval_s = st.number_input(
            "Capture Interval (seconds)",
            min_value=10,
            value=int(s.get("capture_interval_seconds", 60)),
        )
        flash = st.checkbox("Enable Flash During Capture", value=bool(s.get("enable_flash", True)))
        submitted = st.form_submit_button("Save Settings")
        if submitted:
            payload = {
                "min_confidence": min_conf,
                "moderate_threshold": int(mod_t),
                "high_threshold": int(high_t),
                "critical_threshold": int(crit_t),
                "capture_interval_seconds": int(interval_s),
                "enable_flash": flash,
            }
            try:
                r = requests.post(f"{API_BASE}/api/settings", json=payload, timeout=15)
                if r.status_code == 200:
                    st.success("Settings saved. The ESP32-CAM will sync on the next capture.")
                else:
                    st.error(f"Failed to save settings (HTTP {r.status_code}).")
            except Exception as exc:
                st.error(f"Error saving settings: {exc}")

else:
    st.title(page)
    if captures:
        st.metric("Loaded Captures", len(captures))
        st.dataframe(captures, use_container_width=True)
    else:
        st.info("No data available yet.")
