"""Streamlit GUI for OSINT collection and clustering."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Dict, List

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from modules.cluster import cluster_events
from modules.dedup import deduplicate
from modules.scraper import scrape_telegram, scrape_x
from modules.storage import prepare_downloads, save_session

load_dotenv()

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./output")
DEFAULT_TIME_WINDOW = 6
DEFAULT_DEDUP_THRESHOLD = 85

PROFILES: Dict[str, List[str]] = {
    "LIBERO": ["libero italy", "cronaca politica"],
    "UCRAINA": ["Ukraine frontline", "Kharkiv attack"],
    "GAZA": ["Gaza strike", "IDF Gaza"],
}

st.set_page_config(page_title="OSINT Control Room", page_icon="🛰️", layout="wide")
st.title("OSINT Control Room")
st.caption("Raccogli, deduplica e raggruppa fonti social in pochi click.")

if "query_input" not in st.session_state:
    st.session_state.query_input = "\n".join(PROFILES["LIBERO"])
    st.session_state.last_profile = "LIBERO"

if "results" not in st.session_state:
    st.session_state.results = {}

with st.sidebar:
    st.header("Profilo rapido")
    profile = st.selectbox("Scegli profilo", list(PROFILES.keys()), index=list(PROFILES.keys()).index(st.session_state.last_profile))
    if profile != st.session_state.last_profile:
        st.session_state.query_input = "\n".join(PROFILES[profile])
        st.session_state.last_profile = profile
    st.write("Puoi modificare le query manualmente nella scheda Search.")

search_tab, events_tab, settings_tab = st.tabs(["Search", "Events", "Settings"])

with search_tab:
    st.subheader("Ricerca & Raccolta")

    col_left, col_right = st.columns([2, 1])
    with col_left:
        queries_text = st.text_area(
            "Query di ricerca (una per riga)",
            value=st.session_state.query_input,
            height=150,
        )
    with col_right:
        max_items = st.slider("Max risultati per query", min_value=10, max_value=500, value=150, step=10)
        dedup_threshold = st.slider("Soglia dedup (RapidFuzz)", min_value=60, max_value=100, value=DEFAULT_DEDUP_THRESHOLD)
        time_window = st.slider("Finestra eventi (ore)", min_value=1, max_value=24, value=DEFAULT_TIME_WINDOW)

    st.markdown("---")
    st.subheader("Telegram (opzionale)")
    col_tg1, col_tg2 = st.columns([1, 2])
    with col_tg1:
        include_telegram = st.checkbox("Includi Telegram", value=False)
    with col_tg2:
        telegram_channels_input = st.text_input(
            "Canali pubblici (username o link, separati da virgola)",
            placeholder="war_monitor, bellingcat",
        )

    run_button = st.button("🚀 Avvia ricerca", use_container_width=True, type="primary")

    if run_button:
        queries = [q.strip() for q in queries_text.splitlines() if q.strip()]
        telegram_channels = [c.strip() for c in telegram_channels_input.split(",") if c.strip()]

        if not queries:
            st.warning("Inserisci almeno una query valida.")
        else:
            with st.spinner("Raccolgo dati dalle fonti..."):
                try:
                    df_list = []
                    x_df = scrape_x(queries, max_results=max_items)
                    if not x_df.empty:
                        df_list.append(x_df)

                    if include_telegram:
                        tg_df = scrape_telegram(telegram_channels, limit=max_items)
                        if not tg_df.empty:
                            df_list.append(tg_df)

                    if df_list:
                        combined_df = pd.concat(df_list, ignore_index=True)
                    else:
                        combined_df = pd.DataFrame(columns=["platform", "post_id", "content", "url", "date", "username", "query", "metadata"])

                    dedup_df, original_count = deduplicate(combined_df, threshold=dedup_threshold)
                    events = cluster_events(dedup_df, hours_window=time_window)

                    session_label = f"{profile.lower()}_{datetime.utcnow().strftime('%H%M')}"
                    saved = save_session(dedup_df, events, OUTPUT_DIR, session_name=session_label)
                    buffers = prepare_downloads(dedup_df, events)

                    st.session_state.results = {
                        "scraped": len(combined_df),
                        "original": original_count,
                        "dedup": len(dedup_df),
                        "events": events,
                        "posts": dedup_df,
                        "buffers": buffers,
                        "saved": saved,
                    }
                    st.success("Pipeline completata!")
                except Exception as exc:  # pragma: no cover - runtime feedback
                    st.error(f"Errore durante l'esecuzione: {exc}")

    if st.session_state.results.get("posts") is not None:
        results = st.session_state.results
        st.markdown("### Risultati sessione")
        col_a, col_b, col_c = st.columns(3)
        col_a.metric("Post raccolti", results.get("scraped", 0))
        col_b.metric("Dopo dedup", results.get("dedup", 0))
        col_c.metric("Eventi creati", len(results.get("events", [])))

        st.markdown("#### Anteprima post deduplicati")
        st.dataframe(results["posts"][ ["date", "platform", "username", "content", "url"] ], use_container_width=True, hide_index=True)

        st.markdown("#### Esporta")
        col_dl1, col_dl2, col_dl3 = st.columns(3)
        col_dl1.download_button("Scarica CSV", data=results["buffers"]["csv"], file_name="posts_dedup.csv", mime="text/csv")
        col_dl2.download_button("Scarica JSON eventi", data=results["buffers"]["json"], file_name="events.json", mime="application/json")
        col_dl3.download_button("Scarica ZIP completo", data=results["buffers"]["zip"], file_name="osint_session.zip", mime="application/zip")

        saved = results.get("saved")
        if saved:
            st.info(
                f"File salvati in: `{saved.directory}`\\n"
                f"- CSV: `{saved.posts_csv.name}`\\n"
                f"- JSON: `{saved.events_json.name}`\\n"
                f"- ZIP: `{saved.zip_archive.name}`"
            )

with events_tab:
    st.subheader("Eventi correnti")
    events_data = st.session_state.results.get("events", [])
    uploaded_file = st.file_uploader("Carica events.json esistente", type=["json"])
    if uploaded_file:
        try:
            events_data = json.load(uploaded_file)
            st.info("Eventi caricati da file.")
        except json.JSONDecodeError:
            st.error("File JSON non valido.")

    if not events_data:
        st.write("Nessun evento disponibile. Esegui una ricerca o carica un file events.json.")
    else:
        for event in events_data:
            with st.expander(f"{event['event_id']} · {event['title']}"):
                st.markdown(
                    f"**Finestra**: {event['start']} → {event['end']}  |  "
                    f"**Post**: {event['n_items']}  |  "
                    f"**Piattaforme**: {', '.join(f'{k}:{v}' for k, v in event['platforms'].items())}"
                )
                items_df = pd.DataFrame(event["items"]) if event.get("items") else pd.DataFrame()
                if not items_df.empty:
                    st.dataframe(items_df[["date", "platform", "content", "url"]], use_container_width=True, hide_index=True)
                else:
                    st.write("Nessun dettaglio disponibile per questo evento.")

with settings_tab:
    st.subheader("Configurazione ambiente")
    st.write(f"**OUTPUT_DIR**: `{OUTPUT_DIR}`")
    telegram_id = os.getenv("TELEGRAM_API_ID")
    telegram_hash = os.getenv("TELEGRAM_API_HASH")
    if telegram_id and telegram_hash:
        st.success("Credenziali Telegram rilevate. L'app potrà collegarsi ai canali pubblici autorizzati.")
    else:
        st.warning("Per abilitare Telegram, imposta TELEGRAM_API_ID e TELEGRAM_API_HASH nel file .env.")

    st.markdown(
        """
        ### Suggerimenti
        - Personalizza il file `.env` partendo da `.env.example`.
        - Imposta `OUTPUT_DIR` per controllare dove salvare i report.
        - Per Telegram è necessario completare la procedura di login al primo avvio locale.
        """
    )
