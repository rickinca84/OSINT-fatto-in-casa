"""Event clustering utilities."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Dict, List

import pandas as pd

TOKEN_PATTERN = re.compile(r"[\w']+")


@dataclass
class Event:
    event_id: str
    title: str
    start: str
    end: str
    n_items: int
    platforms: Dict[str, int]
    items: List[dict]


def tokenize(text: str) -> List[str]:
    tokens = [t.lower() for t in TOKEN_PATTERN.findall(text or "")]
    return [t for t in tokens if len(t) > 2]


def cluster_events(
    df: pd.DataFrame,
    hours_window: int = 6,
    min_token_overlap: int = 3,
) -> List[dict]:
    """Cluster deduplicated posts into events based on time and token overlap."""

    if df.empty:
        return []

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    df["__tokens"] = df["content"].astype(str).map(lambda x: set(tokenize(x)))
    df["__assigned"] = False

    events: List[Event] = []
    window = timedelta(hours=hours_window)

    for idx, row in df.iterrows():
        if row["__assigned"]:
            continue

        seed_time = row["date"]
        seed_tokens = set(row["__tokens"])
        member_indices = [idx]
        df.at[idx, "__assigned"] = True

        time_mask = (df["date"] >= seed_time - window) & (df["date"] <= seed_time + window)
        candidates = df[time_mask & (~df["__assigned"])]

        event_tokens = set(seed_tokens)

        for c_idx, c_row in candidates.iterrows():
            if not c_row["__tokens"]:
                continue
            overlap = len(event_tokens.intersection(c_row["__tokens"]))
            if overlap >= min_token_overlap:
                member_indices.append(c_idx)
                df.at[c_idx, "__assigned"] = True
                event_tokens.update(c_row["__tokens"])

        event_df = df.loc[member_indices].sort_values("date")
        start_time = event_df["date"].min().isoformat()
        end_time = event_df["date"].max().isoformat()
        title = event_df.iloc[0]["content"]
        title = (title[:77] + "...") if len(title) > 80 else title

        platform_counts = event_df["platform"].value_counts().to_dict()
        event_items = event_df.drop(columns=["__tokens", "__assigned"]).to_dict(orient="records")

        event_id = f"E{len(events) + 1:04d}"
        events.append(
            Event(
                event_id=event_id,
                title=title,
                start=start_time,
                end=end_time,
                n_items=len(event_df),
                platforms=platform_counts,
                items=event_items,
            )
        )

    return [event.__dict__ for event in events]


__all__ = ["cluster_events", "Event", "tokenize"]
