import os
import json
import pandas as pd
import plotly.express as px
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
    @import url('https://fonts.googleapis.com/css2?family=Lora:ital,wght@0,400;0,500;0,600;1,400&family=Space+Grotesk:wght@600;700&display=swap');

    /* 아이콘 폰트(Material Symbols)는 유지하고 본문·위젯 텍스트만 클래식 세리프 서체로 적용 */
    html, body, p, label, input, select, textarea, button,
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stWidgetLabel"] p,
    [data-baseweb="select"] div,
    [data-baseweb="input"] input,
    [data-testid="stCaptionContainer"] p {
        font-family: 'Lora', Georgia, serif !important;
    }

    h1, h2, h3, .artwhere-brand, .artwhere-title, .section-label, .metric-num, .metric-num-orange {
        font-family: 'Space Grotesk', sans-serif !important;
    }

    .stApp {
        background-color: #FAF7F2;
        color: #121212;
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
        padding: 20px 28px;
        margin-bottom: 24px;
    }
    .artwhere-brand {
        font-size: 3.4rem !important;
        font-weight: 700 !important;
        color: #121212 !important;
        letter-spacing: -0.045em !important;
        margin: 0 !important;
        line-height: 1.0 !important;
    }
    .artwhere-title {
        font-size: 1.25rem !important;
        font-weight: 600 !important;
        color: #0625C8 !important;
        letter-spacing: -0.01em !important;
        margin: 8px 0 0 0 !important;
        line-height: 1.25 !important;
    }
    .artwhere-subtitle {
        font-size: 0.96rem;
        color: #3F3D3A;
        margin-top: 6px;
        margin-bottom: 0;
    }
    .accent-dot {
        display: inline-block;
        width: 13px;
        height: 13px;
        background-color: #E84A1B;
        border-radius: 50%;
        margin-right: 11px;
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

    /* 아래쪽 여백을 20px로 확보하여 Data Completeness 캡션과 겹치지 않게 분리 */
    .guide-card {
        background-color: #FFFFFF;
        border: 2.5px solid #121212;
        box-shadow: 6px 6px 0px #E84A1B;
        padding: 20px 22px;
        margin-top: 14px;
        margin-bottom: 20px;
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
        font-family: 'Lora', Georgia, serif !important;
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
    n_text = f"Painted at a pivotal stage of {work['artist']}'s career, this canvas exemplifies the visual breakthroughs of {work['movement']}."
    c_text = f"While visiting {work['museum']} in {work['city'] or 'the city'}, pair your visit with nearby galleries housing {others_str}."
    return ViewingGuide(viewing_highlight=h_text, historical_note=n_text, city_route_tip=c_text)

def generate_ai_guide(work: dict, other_works: list[str], api_key: str) -> tuple[ViewingGuide, str, str]:
    others_text = ", ".join(other_works) if other_works else "none in our curated list"
    city_name = work["city"] or "Unknown"
    prompt = (
        f"You are an art museum guide. Using only the provided metadata "
        f"(Title: {work['title']}, Artist: {work['artist']}, Movement: {work['movement']}, "
        f"Location: {work['museum']}, {city_name}, PrivateCollection: {work['is_private_collection']}), "
        f"write a concise 3-part viewing guide: "
        f"(1) viewing_highlight: one key visual detail to look for (max 30 words), "
        f"(2) historical_note: why this work matters in the artist's career (max 30 words), and "
        f"(3) city_route_tip: a practical tip for visiting {city_name} where {others_text} are also held (max 30 words). "
        f"If PrivateCollection is True, state clearly that public viewing is unavailable. "
        f"Do not guess opening hours or ticket prices. Keep total text under 100 words."
    )
    client = genai.Client(api_key=api_key.strip())

    candidate_models = ["gemini-3-flash-preview", "gemini-2.5-flash"]
    try:
        available = [
            m.name.replace("models/", "")
            for m in client.models.list()
            if "flash" in m.name.lower() and "image" not in m.name.lower() and "audio" not in m.name.lower()
        ]
        for m_name in available:
            if m_name not in candidate_models:
                candidate_models.append(m_name)
    except Exception:
        pass

    last_err = ""
    for model_name in candidate_models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ViewingGuide,
                    temperature=0.3,
                ),
            )
            guide = ViewingGuide.model_validate_json(response.text)
            return guide, "live", model_name
        except Exception as exc:
            last_err = f"{type(exc).__name__}: {str(exc)[:120]}"
            continue

    return demo_guide_engine(work, other_works), "fallback_error", last_err

# ---------------------------------------------------------------------------
# 4. Data Loading
# ---------------------------------------------------------------------------
INDEX_PATH = "data/artworks/index.json"
if not os.path.exists(INDEX_PATH):
    st.error("Missing `data/artworks/index.json`. Run `python fetch_artworks.py` first.")
    st.stop()

with open(INDEX_PATH, "r", encoding="utf-8") as f:
    catalog = json.load(f)

label_to_slug = {item["label"]: item["slug"] for item in catalog}

# ---------------------------------------------------------------------------
# 5. Top Header with Bold ArtWhere Hierarchy & Crisp Emblem
# ---------------------------------------------------------------------------
with st.container():
    st.markdown('<div class="artwhere-header">', unsafe_allow_html=True)
    h_col1, h_col2 = st.columns([0.13, 0.87], vertical_alignment="center")
    with h_col1:
        if os.path.exists("assets/icon.png"):
            st.image("assets/icon.png", use_container_width=True)
        elif os.path.exists("assets/logo.png"):
            st.image("assets/logo.png", use_container_width=True)
    with h_col2:
        st.markdown('<div class="artwhere-brand"><span class="accent-dot"></span>ArtWhere</div>', unsafe_allow_html=True)
        st.markdown('<div class="artwhere-title">Masterpiece Museum Map</div>', unsafe_allow_html=True)
        st.markdown('<p class="artwhere-subtitle">Locate world-renowned artworks across public museums, spot private collections upfront, and generate concise AI viewing guides.</p>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 6. Top Controls
# ---------------------------------------------------------------------------
ctrl1, ctrl2 = st.columns([1.1, 0.9], gap="large")
with ctrl1:
    selected_label = st.selectbox("Select Artist or Movement:", list(label_to_slug.keys()))
with ctrl2:
    byok_key = st.text_input("Optional: Gemini API Key (BYOK)", type="password", placeholder="Paste AIzaSy... key to use your own quota")
    if byok_key != st.session_state["last_byok"]:
        st.session_state["guide_calls"] = 0
        st.session_state["last_byok"] = byok_key

slug = label_to_slug[selected_label]
with open(f"data/artworks/{slug}.json", "r", encoding="utf-8") as f:
    artworks = json.load(f)
    for w in artworks:
    if isinstance(w.get("museum"), str) and "well-known/genid" in w["museum"]:
        w["museum"] = "Private / Unlisted Collection"
        w["is_private_collection"] = True

df = pd.DataFrame(artworks)
df["STATUS"] = df["is_private_collection"].apply(lambda x: "Closed (Private)" if x else "Open")

public_count = int((~df["is_private_collection"]).sum())
private_count = int(df["is_private_collection"].sum())
cities_count = int(df[~df["is_private_collection"]]["city"].dropna().nunique())

m1, m2, m3 = st.columns(3, gap="medium")
with m1:
    st.markdown(f'<div class="metric-box"><div class="metric-num">{public_count}</div><div class="metric-caption">Public Museum Works</div></div>', unsafe_allow_html=True)
with m2:
    st.markdown(f'<div class="metric-box"><div class="metric-num-orange">{private_count}</div><div class="metric-caption">Private Collections (Closed)</div></div>', unsafe_allow_html=True)
with m3:
    st.markdown(f'<div class="metric-box"><div class="metric-num">{cities_count}</div><div class="metric-caption">Cities Worldwide</div></div>', unsafe_allow_html=True)

st.write("")

# ---------------------------------------------------------------------------
# 7. Main Split Workspace
# ---------------------------------------------------------------------------
left_col, right_col = st.columns([1, 1.25], gap="large")

with left_col:
    st.markdown('<div class="section-label">Interactive World Map</div>', unsafe_allow_html=True)
    map_df = df[(~df["is_private_collection"]) & df["latitude"].notna() & df["longitude"].notna()].copy()

    if not map_df.empty:
        fig = px.scatter_geo(
            map_df,
            lat="latitude",
            lon="longitude",
            hover_name="title",
            hover_data={"museum": True, "city": True, "country": True, "latitude": False, "longitude": False},
        )
        fig.update_traces(
            marker=dict(size=14, color="#E84A1B", line=dict(width=2.5, color="#0625C8"), opacity=0.92),
            hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]}<br><i>%{customdata[1]}, %{customdata[2]}</i><extra></extra>",
        )
        fig.update_geos(
            projection_type="natural earth",
            showcountries=True,
            countrycolor="#D6CFC2",
            showcoastlines=True,
            coastlinecolor="#BDB5A6",
            showland=True,
            landcolor="#EFECE6",
            showocean=True,
            oceancolor="#FAF7F2",
            bgcolor="#FAF7F2",
            lataxis_range=[-45, 70],
            lonaxis_range=[-130, 150],
        )
        fig.update_layout(
            margin=dict(l=0, r=0, t=0, b=0),
            height=430,
            paper_bgcolor="#FAF7F2",
            plot_bgcolor="#FAF7F2",
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No public museum coordinates available to plot for this selection.")

with right_col:
    st.markdown('<div class="section-label">Curated Collection Table</div>', unsafe_allow_html=True)
    display_df = df[["image_url", "title", "museum", "city", "STATUS"]].rename(
        columns={"image_url": "PREVIEW", "title": "TITLE", "museum": "MUSEUM", "city": "CITY"}
    )
    display_df["CITY"] = display_df["CITY"].fillna("-")

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={"PREVIEW": st.column_config.ImageColumn("PREVIEW", width="small")},
    )

    st.markdown('<div class="section-label">AI Viewing Guide & Access Notice</div>', unsafe_allow_html=True)
    work_titles = [w["title"] for w in artworks]
    selected_title = st.selectbox("Select Artwork for Viewing Guide:", work_titles)
    active_work = next(w for w in artworks if w["title"] == selected_title)

    if active_work["is_private_collection"]:
        st.markdown(
            f'<div class="private-banner"><strong>⚠️ Private Collection Warning:</strong> '
            f'<em>{active_work["title"]}</em> is held in a private collection (not open to the public) '
            f'and is excluded from map pins.</div>',
            unsafe_allow_html=True,
        )

    if st.button("Generate Viewing Guide", type="primary", use_container_width=True):
        other_in_city = [w["title"] for w in artworks if w["city"] and w["city"] == active_work["city"] and w["title"] != active_work["title"]]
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
            guide, status, detail = generate_ai_guide(active_work, other_in_city, active_key)
            if status == "live":
                st.success(f"Generated live with Gemini ({detail})")
            else:
                st.warning(f"Using offline demo guide due to API fallback ({detail})")

        st.markdown(
            f'<div class="guide-card">'
            f'<div class="guide-item-title">01 / Viewing Highlight</div>'
            f'<div class="guide-item-body">{guide.viewing_highlight}</div>'
            f'<div class="guide-item-title-orange">02 / Historical Note</div>'
            f'<div class="guide-item-body">{guide.historical_note}</div>'
            f'<div class="guide-item-title">03 / City Route Tip</div>'
            f'<div class="guide-item-body" style="margin-bottom:0;">{guide.city_route_tip}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    missing_coords = int(df[(~df["is_private_collection"]) & (df["latitude"].isna())].shape[0])
    st.caption(f"Data Completeness: {len(df)} curated works loaded ({missing_coords} public works without coordinates skipped on map) · Session AI calls: {st.session_state['guide_calls']}/{SESSION_CAP}")
