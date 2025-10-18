"""Text deduplication helpers using RapidFuzz."""
from __future__ import annotations

from typing import Tuple

import pandas as pd
from rapidfuzz import fuzz


def normalize_text(text: str) -> str:
    return " ".join(text.lower().strip().split())


def deduplicate(df: pd.DataFrame, threshold: int = 85) -> Tuple[pd.DataFrame, int]:
    """Remove near-duplicate posts based on fuzzy matching.

    Parameters
    ----------
    df: pd.DataFrame
        Input dataframe containing a ``content`` column.
    threshold: int
        Token set similarity threshold (0-100).

    Returns
    -------
    Tuple[pd.DataFrame, int]
        Deduplicated dataframe and the number of original rows considered.
    """

    if df.empty:
        return df, 0

    df = df.copy()
    df["__norm"] = df["content"].astype(str).map(normalize_text)
    kept_indices = []

    for idx, row in df.iterrows():
        norm_text = row["__norm"]
        if not norm_text:
            kept_indices.append(idx)
            continue
        is_duplicate = False
        for kept_idx in kept_indices:
            candidate = df.at[kept_idx, "__norm"]
            if not candidate:
                continue
            score = fuzz.token_set_ratio(norm_text, candidate)
            if score >= threshold:
                is_duplicate = True
                break
        if not is_duplicate:
            kept_indices.append(idx)

    result = df.loc[kept_indices].drop(columns=["__norm"]).reset_index(drop=True)
    return result, len(df)


__all__ = ["deduplicate", "normalize_text"]
