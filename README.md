# ArtWhere: Masterpiece Museum Map

ArtWhere maps where curated masterpieces from renowned artists and art movements are currently held worldwide, flags non-public private collections upfront, and generates structured 3-bullet AI viewing guides using Google Gemini (`gemini-2.5-flash`).

## Repository Structure
- `streamlit_app.py`: Main Streamlit web application with Bauhaus-inspired gallery UI.
- `fetch_artworks.py`: Keyless Wikidata SPARQL metadata fetcher with Pydantic schema validation.
- `data/artworks/`: Static JSON datasets (`index.json` and `{slug}.json`).
- `.github/workflows/daily_fetch.yml`: Automated daily GitHub Actions sync job.
- `.streamlit/config.toml`: Custom theme palette matched to the ArtWhere logo.
- `assets/logo.png`: Official ArtWhere brand logo.
