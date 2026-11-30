import os
import json
import pandas as pd
import pydeck as pdk
import streamlit as st
from pydantic import BaseModel
from google import genai
from google.genai import types

# ---------------------------------------------------------------------------
# 1. Page Configuration & Bauhaus / Gallery Theme Styling
# ---------------------------------------------------------------------------
icon_path = "assets/icon.png" if os.path.exists("assets/icon.png") else "🏛️"
st.set_page_config(
    page_title="ArtWhere | Masterpiece Museum Map",
    page_icon=icon_path,
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@600;700&display=swap');

    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        background-color: #FAF7F2;
        color: #121212;
    }

    h1, h2, h3, .artwhere-title, .section-label, .metric-num, .metric-num-orange {
        font-family: 'Space Grotesk', sans-serif !important;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1320px;
    }

    .artwhere-header {
        background-color: #FAF7F2;
        border: 2.5px solid #121212;
        box-shadow: 6px 6px 0px #0625C8;
        padding: 18px 26px;
        margin-bottom: 24px;
    }
    .artwhere-title {
        font-size: 2.15rem;
        font-weight: 700;
        color: #121212;
        letter-spacing: -0.03em;
        margin: 0;
        line-height: 1.15;
    }
    .artwhere-subtitle {
        font-size: 0.98rem;
        color: #3F3D3A;
        margin-top: 6px;
        margin-bottom: 0;
    }
    .accent-dot {
        display: inline-block;
        width: 11px;
        height: 11px;
        background-color: #E84A1B;
        border-radius: 50%;
        margin-right: 9px;
        vertical-align: middle;
    }

    .section-label {
        font-size: 1.15rem;
        font-weight: 700;
        color: #121212;
        border-left: 5px solid #0625C8;
        padding-left: 10px;
        margin-bottom: 12px;
        margin-top: 4px;
        letter-spacing: -0.01em;
    }

    .metric-box {
        background-color: #F1ECE3;
        border: 2px solid #121212;
        padding: 12px 16px;
        text-align: left;
    }
    .metric-num {
        font-size: 1.55rem;
        font-weight: 700;
        color: #0625C8;
        line-height: 1.2;
    }
    .metric-num-orange {
        font-size: 1.55rem;
        font-weight: 700;
        color: #E84A1B;
        line-height: 1.2;
    }
    .metric-caption {
        font-size: 0.78rem;
        font-weight: 700;
        color: #121212;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    div.stButton > button[kind="primary"] {
        font-family: 'Space Grotesk', sans-serif !important;
        background-color: #0625C8 !important;
        color: #FFFFFF !important;
        border: 2px solid #121212 !important;
        border-radius: 0px !important;
        box-shadow: 4px 4px 0px #121212 !important;
        font-weight: 700 !important;
        font-size: 1rem !important;
        letter-spacing: 0.01em !important;
        padding: 0.55rem 1.2rem !important;
        transition: all 0.12s ease-in-out;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #E84A1B !important;
        color: #FFFFFF !important;
        transform: translate(1px, 1px);
        box-shadow: 3px 3px 0px #121212 !important;
    }

    .guide-card {
        background-color: #FFFFFF;
        border: 2.5px solid #121212;
        box-shadow: 6px 6px 0px #E84A1B;
        padding: 20px 22px;
        margin-top: 14px;
    }
    .guide-item-title {
        font-family: 'Space Grotesk', sans-serif !important;
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #0625C8;
        margin-bottom: 4px;
    }
    .guide-item-title-orange {
        font-family: 'Space Grotesk', sans-serif !important;
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #E84A1B;
        margin-bottom: 4px;
    }
    .guide-item-body {
        font-size: 0.96rem;
        line-height: 1.6;
        color: #121212;
        margin-bottom: 14px;
    }

    .private-banner {
        background-color: #FFF3EE;
        border: 2px solid #E84A1B;
        border-left: 6px solid #E84A1B;
        padding: 12px 16px;
        margin: 10px 0 14px 0;
        color: #121212;
        font-size: 0.92rem;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 2. Pydantic Schema & Session State
# ---------------------------------------------------------------------------
class ViewingGuide(BaseModel):
    viewing_highlight: str
    historical_note: str
    city_route_tip: str

SESSION_CAP = 5
if "guide_calls" not in st.session_state:
    st.session_state["guide_calls"] = 0
if "last_byok" not in st.session_state:
    st.session_state["last_byok"] = ""

# ---------------------------------------------------------------------------
# 3. Dual-Path Viewing Guide Engine
# ---------------------------------------------------------------------------
def demo_guide_engine(work: dict, other_works: list[str]) -> ViewingGuide:
    if work["is_private_collection"]:
        h_text = f"'{work['title']}' is currently held in a private collection, so public in-person viewing is unavailable."
        n_text = f"Created by {work['artist']} ({work['movement']}), this masterpiece remains an essential milestone in the artist's documented oeuvre."
        c_text = "Because this work is not open to the public, choose any 'Open' museum work from the collection table to plan a visitable itinerary."
        return ViewingGuide(viewing_highlight=h_text, historical_note=n_text, city_route_tip=c_text)

    others_str = ", ".join(other_works[:2]) if other_works else "other regional masterpieces"
    h_text = f"Focus on {work['artist']}'s signature {work['movement']} brushwork, light modulation, and spatial framing in '{work['title']}'."
