# OSINT Control Room

Streamlit-based OSINT workstation that aggregates X/Twitter and optional Telegram content, deduplicates the results and clusters them into events for rapid situational awareness.

## Features
- Multi-query search via `snscrape` without official APIs
- Optional Telegram ingestion using `Telethon`
- RapidFuzz deduplication with configurable threshold
- Event clustering by time window and shared keywords
- Export deduplicated posts (CSV), clustered events (JSON) and ready-to-share ZIP bundles
- Profiles sidebar with default queries for LIBERO, UCRAINA and GAZA contexts

## Project Structure
```
osint_gui/
  app.py                # Streamlit application entrypoint
  modules/
    scraper.py          # X/Twitter & Telegram scrapers
    dedup.py            # RapidFuzz deduplication utilities
    cluster.py          # Event grouping logic
    storage.py          # Session persistence & ZIP tooling
requirements.txt
.env.example
Dockerfile
docker-compose.yml
```

## Getting Started
1. Clone the repository and create a virtual environment (Python 3.10+).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and adjust `OUTPUT_DIR`. If you want Telegram support, set `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` from [my.telegram.org](https://my.telegram.org).
4. Launch the Streamlit interface:
   ```bash
   streamlit run osint_gui/app.py
   ```
5. Open the provided local URL in your browser, pick a profile or customise queries, and press **Avvia ricerca**.

## Docker Usage
Build and run the container with Docker Compose:
```bash
docker-compose up --build
```
The application will be available at `http://localhost:8501`.

## Notes
- Telegram access requires completing the Telethon login flow on first run.
- ZIP archives contain both the deduplicated CSV and clustered events JSON for easy sharing.
- All exports are stored inside the directory specified by `OUTPUT_DIR` (default: `./output`).
