"""Storage utilities for exporting OSINT sessions."""
from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class SavedSession:
    directory: Path
    posts_csv: Path
    events_json: Path
    zip_archive: Path


_SLUG_RE = re.compile(r"[^a-zA-Z0-9]+")


def _slugify(value: str) -> str:
    value = value.strip().lower()
    value = _SLUG_RE.sub("-", value)
    value = value.strip("-")
    return value or "session"


def save_session(
    posts_df: pd.DataFrame,
    events: List[Dict],
    output_dir: str,
    session_name: Optional[str] = None,
) -> SavedSession:
    """Persist CSV, JSON and ZIP artefacts for a scraping session."""

    base_dir = Path(output_dir or "./output").expanduser().resolve()
    timestamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    slug = _slugify(session_name or "osint")
    session_dir = base_dir / f"{timestamp}-{slug}"
    session_dir.mkdir(parents=True, exist_ok=True)

    posts_path = session_dir / "posts_dedup.csv"
    events_path = session_dir / "events.json"
    zip_path = session_dir / "bundle.zip"

    posts_df.to_csv(posts_path, index=False)
    with events_path.open("w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)

    create_zip_archive(posts_path, events_path, zip_path)

    return SavedSession(
        directory=session_dir,
        posts_csv=posts_path,
        events_json=events_path,
        zip_archive=zip_path,
    )


def create_zip_archive(csv_path: Path, json_path: Path, zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(csv_path, arcname=csv_path.name)
        zf.write(json_path, arcname=json_path.name)
    return zip_path


def prepare_downloads(posts_df: pd.DataFrame, events: List[Dict]) -> Dict[str, io.BytesIO]:
    """Create in-memory download buffers for Streamlit widgets."""

    csv_buffer = io.StringIO()
    posts_df.to_csv(csv_buffer, index=False)
    csv_bytes = io.BytesIO(csv_buffer.getvalue().encode("utf-8"))

    json_buffer = io.BytesIO(json.dumps(events, ensure_ascii=False, indent=2).encode("utf-8"))

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("posts_dedup.csv", csv_buffer.getvalue())
        zf.writestr("events.json", json_buffer.getvalue().decode("utf-8"))
    zip_buffer.seek(0)

    csv_bytes.seek(0)
    json_buffer.seek(0)

    return {
        "csv": csv_bytes,
        "json": json_buffer,
        "zip": zip_buffer,
    }


__all__ = ["save_session", "create_zip_archive", "prepare_downloads", "SavedSession"]
