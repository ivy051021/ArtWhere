import os
import json
import pandas as pd
import pydeck as pdk
import streamlit as st
from pydantic import BaseModel, ValidationError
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

# Palette extracted directly from ArtWhere logo:
# Warm Gallery Off-White: #FAF7F2 | Soft Sand Card: #F1ECE3
# Klein Cobalt Blue: #0625C8 | Vermilion Orange: #E84A1B | Frame Black: #121212
st.markdown("""
<style>
    .stApp {
        background-color: #FAF7F2;
        color: #121212;
    }
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1320px;
    }

    /* Bauhaus-framed top header banner */
    .artwhere-header {
        background-color: #FAF7F2;
        border: 2.5px solid #121212;
        box-shadow: 6px 6px 0px #0625C8;
        padding: 18px 26px;
        margin-bottom: 24px;
    }
    .artwhere-title {
        font-size: 2.05rem;
        font-weight: 800;
        color: #121212;
        letter-spacing: -0.02em;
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
        margin-right: 8px;
        vertical-align: middle;
    }

    /* Section headers with geometric accent bar */
    .section-label {
        font-size: 1.1rem;
        font-weight: 700;
        color: #121212;
        border-left: 5px solid #0625C8;
        padding-left: 10px;
        margin-bottom: 12px;
        margin-top: 4px;
    }

    /* Metric strip cards */
    .metric-box {
        background-color: #F1ECE3;
        border: 2px solid #121212;
        padding: 12px 16px;
        text-align: left;
    }
    .metric-num {
        font-size: 1.45rem;
        font-weight: 800;
        color: #0625C8;
        line-height: 1.2;
    }
    .metric-num-orange {
        font-size: 1.45rem;
        font-weight: 800;
        color: #E84A1B;
        line-height: 1.2;
    }
    .metric-caption {
        font-size: 0.8rem;
        font-weight: 600;
        color: #121212;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    /* Primary action button styled in Klein Blue with crisp black frame */
    div.stButton > button[kind="primary"] {
        background-color: #0625C8 !important;
        color: #FFFFFF !important;
        border: 2px solid #121212 !important;
        border-radius: 0px !important;
        box-shadow: 4px 4px 0px #121212 !important;
        font-weight: 700 !important;
        padding: 0.55rem 1.2rem !important;
        transition: all 0.12s ease-in-out;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #E84A1B !important;
        color: #FFFFFF !important;
        transform: translate(1px, 1px);
        box-shadow: 3px 3px 0px #121212 !important;
    }

    /* Structured AI Viewing Guide Card */
    .guide-card {
        background-color: #FFFFFF;
        border: 2.5px solid #121212;
        box-shadow: 6px 6px 0px #E84A1B;
        padding: 20px 22px;
        margin-top: 14px;
    }
    .guide-item-title {
        font-size: 0.82rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #0625C8;
        margin-bottom: 3px;
    }
    .guide-item-title-orange {
        font-size: 0.82rem;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #E84A1B;
        margin-bottom: 3px;
    }
    .guide-item-body {
        font-size: 0.96rem;
        line-height: 1.55;
        color: #121212;
        margin-bottom: 14px;
    }

    /* Private collection warning banner */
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
# 3. Dual-Path Viewing Guide Engine (Gemini Free Tier + Rule-Based Fallback)
# ---------------------------------------------------------------------------
def demo_guide_engine(work: dict, other_works: list[str]) -> ViewingGuide:
    if work["is_private_collection"]:
        return ViewingGuide(
            viewing_highlight=(
                f"'{work['title']}' is currently held in a private collection, "
                f"so public in-person viewing is unavailable."
            ),
            historical_note=(
                f"Created by {work['artist']} ({work['movement']}), this masterpiece remains "
                f"an essential milestone in the artist's documented oeuvre."
            ),
            city_route_tip=(
                "Because this work is not open to the public, choose any 'Open' museum work "
                "from the collection table to plan a visitable itinerary."
            ),
        )
    others_str = ", ".join(other_works[:2]) if other_works else "other regional masterpieces"
    return ViewingGuide(
        viewing_highlight=(
            f"Focus on {work['artist']}'s signature {work['movement']} brushwork, "
            f"light modulation, and spatial framing in '{work['title']}'."
        ),
        historical_note=(
            f"Painted at a pivotal stage of {work['artist']}'s career, this canvas "
            f"exemplifies the visual breakthroughs of {work['movement']}."
        ),
        city_route_tip=(
            f"While visiting {work['museum']} in {work['city'] or 'the city'}, "
            f"pair your visit with nearby galleries housing {others_str}."
        ),
    )

def generate_ai_guide(work: dict, other_works: list[str], api_key: str) -> tuple[ViewingGuide, str]:
    others_text = ", ".join(other_works) if other_works else "none in our curated list"
    prompt = (
        f"You are an art museum guide. Using only the provided metadata "
        f"(Title: {work['title']}, Artist: {work['artist']}, Movement: {work['movement']}, "
        f"Location: {work['museum']}, {work['city'] or 'Unknown'}, "
        f"PrivateCollection: {work['is_private_collection']}), write a 3-bullet viewing guide: "
        f"(1) viewing_highlight: one key visual detail to look for, "
        f"(2) historical_note: why this work matters in the artist's career, and "
        f"(3) city_route_tip: a practical tip for visiting {work['city'] or 'the city'} "
        f"where {others_text} are also held. "
        f"If PrivateCollection is True, state clearly that public viewing is unavailable. "
        f"Do not guess opening hours or ticket prices. Keep total text under 120 words."
    )
    client = genai.Client(api_key=api_key)
    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ViewingGuide,
                    temperature=0.3,
                ),
            )
            guide = ViewingGuide.model_validate_json(response.text)
            word_count = len(f"{guide.viewing_highlight} {guide.historical_note} {guide.city_route_tip}".split())
            if word_count <= 120:
                return guide, "live"
        except (ValidationError, Exception):
            if attempt == 1:
                return demo_guide_engine(work, other_works), "fallback_error"
    return demo_guide_engine(work, other_works), "fallback_error"

# ---------------------------------------------------------------------------
# 4. Data Loading (Local Static JSON from GitHub Repository)
# ---------------------------------------------------------------------------
INDEX_PATH = "data/artworks/index.json"
if not os.path.exists(INDEX_PATH):
    st.error("Missing `data/artworks/index.json`. Run `python fetch_artworks.py` first.")
    st.stop()

with open(INDEX_PATH, "r", encoding="utf-8") as f:
    catalog = json.load(f)

label_to_slug = {item["label"]: item["slug"] for item in catalog}

# ---------------------------------------------------------------------------
# 5. Top Header with Official ArtWhere Logo
# ---------------------------------------------------------------------------
with st.container():
    st.markdown('<div class="artwhere-header">', unsafe_allow_html=True)
    h_col1, h_col2 = st.columns([0.16, 0.84], vertical_alignment="center")
    with h_col1:
        if os.path.exists("assets/logo.png"):
            st.image("assets/logo.png", use_container_width=True)
    with h_col2:
        st.markdown(
            '<h1 class="artwhere-title"><span class="accent-dot"></span>Masterpiece Museum Map</h1>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<p class="artwhere-subtitle">Locate world-renowned artworks across public museums, '
            'spot private collections upfront, and generate concise AI viewing guides.</p>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 6. Top Controls: [1] Artist/Movement Dropdown & [2] Optional BYOK Input
# ---------------------------------------------------------------------------
ctrl1, ctrl2 = st.columns([1.1, 0.9], gap="large")
with ctrl1:
    selected_label = st.selectbox("Select Artist or Movement:", list(label_to_slug.keys()))
with ctrl2:
    byok_key = st.text_input(
        "Optional: Gemini API Key (BYOK)",
        type="password",
        placeholder="Paste AIzaSy... key to use your own quota",
    )
    if byok_key != st.session_state["last_byok"]:
        st.session_state["guide_calls"] = 0
        st.session_state["last_byok"] = byok_key

slug = label_to_slug[selected_label]
with open(f"data/artworks/{slug}.json", "r", encoding="utf-8") as f:
    artworks = json.load(f)

df = pd.DataFrame(artworks)
df["STATUS"] = df["is_private_collection"].apply(lambda x: "Closed (Private)" if x else "Open")

public_count = int((~df["is_private_collection"]).sum())
private_count = int(df["is_private_collection"].sum())
cities_count = int(df[~df["is_private_collection"]]["city"].dropna().nunique())

# Quick summary metrics aligned with logo palette
m1, m2, m3 = st.columns(3, gap="medium")
with m1:
    st.markdown(
        f'<div class="metric-box"><div class="metric-num">{public_count}</div>'
        f'<div class="metric-caption">Public Museum Works</div></div>',
        unsafe_allow_html=True,
    )
with m2:
    st.markdown(
        f'<div class="metric-box"><div class="metric-num-orange">{private_count}</div>'
        f'<div class="metric-caption">Private Collections (Closed)</div></div>',
        unsafe_allow_html=True,
    )
with m3:
    st.markdown(
        f'<div class="metric-box"><div class="metric-num">{cities_count}</div>'
        f'<div class="metric-caption">Cities Worldwide</div></div>',
        unsafe_allow_html=True,
    )

st.write("")

# ---------------------------------------------------------------------------
# 7. Main Split Workspace: [4] Interactive Map (Left) & [5][3][6] Table + Guide (Right)
# ---------------------------------------------------------------------------
left_col, right_col = st.columns([1, 1.25], gap="large")

with left_col:
    st.markdown('<div class="section-label">Interactive World Map</div>', unsafe_allow_html=True)
    map_df = df[
        (~df["is_private_collection"]) & df["latitude"].notna() & df["longitude"].notna()
    ].copy()

    if not map_df.empty:
        layer = pdk.Layer(
            "ScatterplotLayer",
            data=map_df,
            get_position="[longitude, latitude]",
            get_fill_color=[232, 74, 27, 225],   # #E84A1B Vermilion Orange pin
            get_line_color=[6, 37, 200, 255],    # #0625C8 Klein Blue ring
            line_width_min_pixels=2,
            stroked=True,
            get_radius=140000,
            radius_min_pixels=8,
            radius_max_pixels=22,
            pickable=True,
        )
        view_state = pdk.ViewState(
            latitude=float(map_df["latitude"].mean()),
            longitude=float(map_df["longitude"].mean()),
            zoom=1.35,
            pitch=0,
        )
        tooltip = {
            "html": "<b>{title}</b><br/>{museum}<br/><i>{city}, {country}</i>",
            "style": {
                "backgroundColor": "#121212",
                "color": "#FAF7F2",
                "border": "2px solid #0625C8",
                "fontSize": "12px",
            },
        }
        st.pydeck_chart(
            pdk.Deck(
                layers=[layer],
                initial_view_state=view_state,
                tooltip=tooltip,
                map_style="light",
            ),
            use_container_width=True,
        )
    else:
        st.info("No public museum coordinates available to plot for this selection.")

with right_col:
    st.markdown('<div class="section-label">Curated Collection Table</div>', unsafe_allow_html=True)
    display_df = df[["image_url", "title", "museum", "city", "STATUS"]].rename(
        columns={
            "image_url": "PREVIEW",
            "title": "TITLE",
            "museum": "MUSEUM",
            "city": "CITY",
        }
    )
    display_df["CITY"] = display_df["CITY"].fillna("-")

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "PREVIEW": st.column_config.ImageColumn("PREVIEW", width="small"),
        },
    )

    st.markdown('<div class="section-label">AI Viewing Guide & Access Notice</div>', unsafe_allow_html=True)
    work_titles = [w["title"] for w in artworks]
    selected_title = st.selectbox("Select Artwork for Viewing Guide:", work_titles)
    active_work = next(w for w in artworks if w["title"] == selected_title)

    # Explicit Private Collection Warning
    if active_work["is_private_collection"]:
        st.markdown(
            f'<div class="private-banner"><strong>⚠️ Private Collection Warning:</strong> '
            f'<em>{active_work["title"]}</em> is held in a private collection (not open to the public) '
            f'and is excluded from map pins.</div>',
            unsafe_allow_html=True,
        )

    if st.button("Generate Viewing Guide", type="primary", use_container_width=True):
        other_in_city = [
            w["title"]
            for w in artworks
            if w["city"] and w["city"] == active_work["city"] and w["title"] != active_work["title"]
        ]
        try:
            secret_key = st.secrets.get("GEMINI_API_KEY", "")
        except Exception:
            secret_key = ""

        active_key = byok_key.strip() or os.environ.get("GEMINI_API_KEY", "") or secret_key

        if not active_key:
            guide = demo_guide_engine(active_work, other_in_city)
            st.info("Running in Offline Demo Mode (no Gemini API key provided).")
        elif st.session_state["guide_calls"] >= SESSION_CAP and not byok_key.strip():
            guide = demo_guide_engine(active_work, other_in_city)
            st.warning("Session AI limit reached (5/5); showing offline demo guide.")
        else:
            st.session_state["guide_calls"] += 1
            guide, status = generate_ai_guide(active_work, other_in_city, active_key)
            if status == "fallback_error":
                st.warning("Using offline demo guide due to formatting/API fallback.")

        st.markdown(
            f"""
            <div class="guide-card">
                <div class="guide-item-title">01 / Viewing Highlight</div>
                <div class="guide-item-body">{guide.viewing_highlight}</div>
                <div class="guide-item-title-orange">02 / Historical Note</div>
                <div class="guide-item-body">{guide.historical_note}</div>
                <div class="guide-item-title">03 / City Route Tip</div>
                <div class="guide-item-body" style="margin-bottom:0;">{guide.city_route_tip}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    missing_coords = int(df[(~df["is_private_collection"]) & (df["latitude"].isna())].shape[0])
    st.caption(
        f"Data Completeness: {len(df)} curated works loaded "
        f"({missing_coords} public works without coordinates skipped on map) · "
        f"Session AI calls: {st.session_state['guide_calls']}/{SESSION_CAP}"
    )
