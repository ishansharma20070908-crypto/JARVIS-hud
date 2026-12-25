import asyncio
import urllib.parse
from datetime import datetime, timezone, timedelta
import psutil
import requests
import streamlit as st
import edge_tts
from ytmusicapi import YTMusic
from google import genai
from google.genai import types
from elevenlabs.client import ElevenLabs

# --- PAGE CONFIG ---
st.set_page_config(page_title="J.A.R.V.I.S. HUD", page_icon="⚡", layout="wide")

# --- SESSION STATE ---
if "tasks" not in st.session_state:
    st.session_state.tasks = [
        {"text": "Run system diagnostics", "done": True},
        {"text": "Review engineering notes", "done": False},
        {"text": "Calibrate voice core", "done": False},
    ]
if "city" not in st.session_state:
    st.session_state.city = "Mysuru"
if "protocol_mode" not in st.session_state:
    st.session_state.protocol_mode = "STANDARD"
if "last_reply" not in st.session_state:
    st.session_state.last_reply = "All systems are operational, sir. Movie protocol commands are online."
if "last_audio_hash" not in st.session_state:
    st.session_state.last_audio_hash = None
if "pending_audio" not in st.session_state:
    st.session_state.pending_audio = None
if "quick_link" not in st.session_state:
    st.session_state.quick_link = None

# --- DYNAMIC PROTOCOL THEME ---
THEMES = {
    "STANDARD": {
        "accent": "#00e5ff",
        "accent_rgb": "0, 229, 255",
        "bg_center": "#081828",
        "status_label": "AI CORE ONLINE",
        "suit_status": "MARK 85 — STANDBY",
    },
    "COMBAT": {
        "accent": "#ff3b3b",
        "accent_rgb": "255, 59, 59",
        "bg_center": "#2a0808",
        "status_label": "HOUSE PARTY PROTOCOL",
        "suit_status": "WEAPONS & THRUSTERS HOT",
    },
    "STEALTH": {
        "accent": "#a855f7",
        "accent_rgb": "168, 85, 247",
        "bg_center": "#160a28",
        "status_label": "STEALTH MODE ACTIVE",
        "suit_status": "LOW-SIGNATURE CLOAK",
    },
}
theme = THEMES.get(st.session_state.protocol_mode, THEMES["STANDARD"])
ACCENT = theme["accent"]
ACCENT_RGB = theme["accent_rgb"]
BG_CENTER = theme["bg_center"]

# --- CUSTOM IRON MAN HUD CSS ---
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@400;600;800&family=Rajdhani:wght@400;600&display=swap');

.stApp {{
    background: radial-gradient(circle at center, {BG_CENTER} 0%, #03070e 85%);
    color: #e2f7ff;
    font-family: 'Rajdhani', sans-serif;
}}
header[data-testid="stHeader"] {{ background: transparent; }}

.hud-panel {{
    background: rgba(6, 18, 30, 0.68);
    border: 1px solid rgba({ACCENT_RGB}, 0.5);
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 14px;
    box-shadow: 0 0 18px rgba({ACCENT_RGB}, 0.16), inset 0 0 12px rgba({ACCENT_RGB}, 0.08);
    backdrop-filter: blur(8px);
}}
.hud-title {{
    font-family: 'Orbitron', sans-serif;
    font-size: 0.78rem;
    letter-spacing: 2px;
    color: {ACCENT};
    border-bottom: 1px solid rgba({ACCENT_RGB}, 0.3);
    padding-bottom: 6px;
    margin-bottom: 10px;
    text-transform: uppercase;
}}
.clock-box {{
    text-align: center;
    font-family: 'Orbitron', sans-serif;
    margin-bottom: 10px;
}}
.clock-time {{
    font-size: 2.2rem;
    font-weight: 800;
    color: #ffffff;
    text-shadow: 0 0 16px {ACCENT};
}}
.clock-date {{
    font-size: 0.85rem;
    letter-spacing: 3px;
    color: {ACCENT};
}}
.bar-label {{
    display: flex;
    justify-content: space-between;
    font-size: 0.85rem;
    margin-top: 6px;
}}
.bar-bg {{
    width: 100%;
    height: 6px;
    background: rgba({ACCENT_RGB}, 0.18);
    border-radius: 4px;
    overflow: hidden;
    margin-top: 2px;
}}
.bar-fill {{
    height: 100%;
    background: {ACCENT};
    box-shadow: 0 0 8px {ACCENT};
}}

/* Animated Arc Reactor Core */
.reactor-wrap {{
    display: flex;
    justify-content: center;
    align-items: center;
    height: 220px;
    position: relative;
}}
.ring {{ position: absolute; border-radius: 50%; border: 2px solid transparent; }}
.ring-outer {{
    width: 195px; height: 195px;
    border-top: 3px solid {ACCENT};
    border-bottom: 3px solid {ACCENT};
    box-shadow: 0 0 25px rgba({ACCENT_RGB}, 0.5);
    animation: spin 10s linear infinite;
}}
.ring-mid {{
    width: 150px; height: 150px;
    border-left: 3px dashed {ACCENT};
    border-right: 3px dashed {ACCENT};
    animation: spin-rev 7s linear infinite;
}}
.ring-inner {{
    width: 105px; height: 105px;
    border: 2px solid {ACCENT};
    background: radial-gradient(circle, rgba({ACCENT_RGB}, 0.3) 0%, rgba(10,15,25,0.75) 75%);
    box-shadow: 0 0 30px rgba({ACCENT_RGB}, 0.75);
    display: flex; flex-direction: column; justify-content: center; align-items: center;
    font-family: 'Orbitron', sans-serif;
    text-align: center;
    animation: pulse 2.4s ease-in-out infinite;
}}
.core-name {{ font-size: 0.9rem; font-weight: 800; color: #ffffff; letter-spacing: 2px; }}
.core-sub {{ font-size: 0.52rem; color: {ACCENT}; letter-spacing: 1px; margin-top: 3px; }}

@keyframes spin {{ 100% {{ transform: rotate(360deg); }} }}
@keyframes spin-rev {{ 100% {{ transform: rotate(-360deg); }} }}
@keyframes pulse {{
    0%, 100% {{ transform: scale(1); box-shadow: 0 0 22px rgba({ACCENT_RGB}, 0.55); }}
    50% {{ transform: scale(1.05); box-shadow: 0 0 38px rgba({ACCENT_RGB}, 0.95); }}
}}

/* Waveform bars */
.wave {{ display: flex; align-items: center; justify-content: center; gap: 5px; height: 34px; }}
.wave span {{
    width: 4px; background: {ACCENT}; border-radius: 3px;
    box-shadow: 0 0 8px {ACCENT}; animation: waveAnim 1.1s ease-in-out infinite;
}}
.wave span:nth-child(2) {{ animation-delay: 0.15s; }}
.wave span:nth-child(3) {{ animation-delay: 0.3s; }}
.wave span:nth-child(4) {{ animation-delay: 0.45s; }}
.wave span:nth-child(5) {{ animation-delay: 0.6s; }}
.wave span:nth-child(6) {{ animation-delay: 0.35s; }}
.wave span:nth-child(7) {{ animation-delay: 0.2s; }}
@keyframes waveAnim {{
    0%, 100% {{ height: 8px; opacity: 0.5; }}
    50% {{ height: 30px; opacity: 1; }}
}}

.caption-bar {{
    background: rgba(5, 15, 28, 0.85);
    border-left: 4px solid {ACCENT};
    border-radius: 6px;
    padding: 12px 16px;
    font-size: 1.05rem;
    color: #ffffff;
    margin-top: 10px;
}}
.launch-btn {{
    display: block;
    text-align: center;
    margin-top: 10px;
    padding: 10px;
    border: 1px solid {ACCENT};
    border-radius: 8px;
    background: rgba({ACCENT_RGB}, 0.16);
    color: #ffffff !important;
    text-decoration: none;
    font-family: 'Orbitron', sans-serif;
    font-size: 0.85rem;
    letter-spacing: 1px;
    box-shadow: 0 0 12px rgba({ACCENT_RGB}, 0.35);
}}
</style>
""", unsafe_allow_html=True)

# --- WEATHER HELPER ---
@st.cache_data(ttl=600)
def get_weather(city: str):
    try:
        geo = requests.get(
            f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1", timeout=5
        ).json()
        if not geo.get("results"):
            return None
        loc = geo["results"][0]
        w = requests.get(
            f"https://api.open-meteo.com/v1/forecast?latitude={loc['latitude']}&longitude={loc['longitude']}"
            "&current=temperature_2m,relative_humidity_2m,wind_speed_10m",
            timeout=5,
        ).json()["current"]
        return {
            "city": f"{loc['name']}, {loc.get('country_code', '')}",
            "temp": round(w["temperature_2m"]),
            "humidity": w["relative_humidity_2m"],
            "wind": round(w["wind_speed_10m"]),
        }
    except Exception:
        return None

# --- MOVIE & UTILITY VOICE COMMAND TOOLS ---
def set_hud_protocol(mode: str) -> str:
    """Switches the HUD protocol mode. Allowed values: 'STANDARD', 'COMBAT' (for House Party Protocol / Red Alert), or 'STEALTH'."""
    m = mode.strip().upper()
    if m not in THEMES:
        m = "STANDARD"
    st.session_state.protocol_mode = m
    return f"HUD protocol switched to {m} mode."

def run_system_diagnostics() -> str:
    """Runs a full Iron Man-style system diagnostic check of CPU, memory, storage, and Arc Reactor core."""
    cpu = int(psutil.cpu_percent(interval=0.1))
    mem = int(psutil.virtual_memory().percent)
    disk = int(psutil.disk_usage("/").percent)
    pending = sum(1 for t in st.session_state.tasks if not t["done"])
    return (
        f"Diagnostics complete: Arc Reactor output at 100%, CPU load {cpu}%, "
        f"memory {mem}%, storage {disk}%, and {pending} pending daily objectives."
    )

def initiate_clean_slate_protocol() -> str:
    """Executes the Clean Slate Protocol: clears all completed objectives and resets active launch links."""
    before = len(st.session_state.tasks)
    st.session_state.tasks = [t for t in st.session_state.tasks if not t["done"]]
    removed = before - len(st.session_state.tasks)
    st.session_state.quick_link = None
    return f"Clean Slate Protocol complete. Purged {removed} completed objectives and cleared active links."

def drop_the_needle(query: str = "") -> str:
    """Finds the exact song on YouTube Music and prepares a direct-play launch button."""
    if query.strip():
        try:
            ytm = YTMusic()
            results = ytm.search(query.strip(), filter="songs", limit=1)
            if results and "videoId" in results[0]:
                song = results[0]
                url = f"https://music.youtube.com/watch?v={song['videoId']}"
                title = song.get("title", query.strip())
                artist = song["artists"][0]["name"] if song.get("artists") else ""
                label = f"PLAY: {title.upper()}" + (f" — {artist.upper()}" if artist else "")
                st.session_state.quick_link = {"label": label, "url": url}
                return f"Queued '{title}' on YouTube Music, sir."
        except Exception:
            pass
        url = f"https://music.youtube.com/search?q={urllib.parse.quote(query.strip())}"
        label = f"SEARCH MUSIC: {query.upper()}"
    else:
        url = "https://music.youtube.com"
        label = "LAUNCH YOUTUBE MUSIC"

    st.session_state.quick_link = {"label": label, "url": url}
    return f"Audio system queued for {query or 'YouTube Music'}."

def add_objective(task_name: str) -> str:
    """Adds a new task or objective to the user's Daily Objectives list."""
    st.session_state.tasks.append({"text": task_name, "done": False})
    return f"Added '{task_name}' to Daily Objectives."

def complete_objective(task_keyword: str) -> str:
    """Marks an existing objective as completed by matching a keyword in its name."""
    for task in st.session_state.tasks:
        if task_keyword.lower() in task["text"].lower():
            task["done"] = True
            return f"Marked '{
