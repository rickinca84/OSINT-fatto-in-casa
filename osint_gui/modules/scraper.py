"""Utilities for scraping social platforms."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class ScrapedItem:
    """Standard representation of a scraped post."""

    platform: str
    post_id: str
    content: str
    url: str
    date: datetime
    username: Optional[str] = None
    metadata: Optional[dict] = None


def _import_snscrape():
    try:
        import snscrape.modules.twitter as sntwitter
    except ImportError as exc:  # pragma: no cover - dependency issue reported at runtime
        raise RuntimeError(
            "snscrape is required for X/Twitter scraping. Install dependencies from requirements.txt."
        ) from exc
    return sntwitter


def scrape_x(queries: Iterable[str], max_results: int = 100) -> pd.DataFrame:
    """Scrape X/Twitter posts for each query using snscrape.

    Parameters
    ----------
    queries: Iterable[str]
        A list of search queries.
    max_results: int
        Maximum number of posts per query.

    Returns
    -------
    pd.DataFrame
        DataFrame with unified schema for downstream processing.
    """

    sntwitter = _import_snscrape()
    rows: List[dict] = []
    queries = [q.strip() for q in queries if q and q.strip()]

    for query in queries:
        scraper = sntwitter.TwitterSearchScraper(query)
        for i, tweet in enumerate(scraper.get_items()):
            if i >= max_results:
                break
            username = tweet.user.username if getattr(tweet, "user", None) else None
            if username:
                url = f"https://twitter.com/{username}/status/{tweet.id}"
            else:
                url = f"https://twitter.com/i/web/status/{tweet.id}"
            rows.append(
                {
                    "platform": "x",
                    "post_id": str(tweet.id),
                    "content": tweet.content or "",
                    "url": url,
                    "date": tweet.date,
                    "username": username,
                    "query": query,
                    "metadata": {
                        "lang": getattr(tweet, "lang", None),
                        "raw": getattr(tweet, "rawContent", None),
                    },
                }
            )

    df = pd.DataFrame(rows)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df


def scrape_telegram(
    channels: Iterable[str],
    limit: int = 100,
    api_id: Optional[int] = None,
    api_hash: Optional[str] = None,
) -> pd.DataFrame:
    """Fetch recent messages from public Telegram channels.

    Parameters
    ----------
    channels: Iterable[str]
        List of channel usernames or invite links.
    limit: int
        Maximum number of messages per channel.
    api_id: Optional[int]
        Telegram API ID. If not provided, the function will attempt to
        load it from the environment variable ``TELEGRAM_API_ID``.
    api_hash: Optional[str]
        Telegram API hash. If not provided, the function will attempt to
        load it from the environment variable ``TELEGRAM_API_HASH``.

    Returns
    -------
    pd.DataFrame
        DataFrame containing Telegram messages. Empty if credentials or channels missing.
    """

    channels = [c.strip() for c in channels if c and c.strip()]
    if not channels:
        return pd.DataFrame()

    api_id = api_id or os.getenv("TELEGRAM_API_ID")
    api_hash = api_hash or os.getenv("TELEGRAM_API_HASH")

    if not api_id or not api_hash:
        logger.warning("Telegram scraping skipped: missing TELEGRAM_API_ID/HASH")
        return pd.DataFrame()

    try:
        api_id_int = int(api_id)
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_API_ID must be an integer") from exc

    try:
        from telethon import TelegramClient
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("telethon is required for Telegram scraping.") from exc

    session_name = "osint_session"
    client = TelegramClient(session_name, api_id_int, api_hash)

    rows: List[dict] = []

    async def _collect():
        await client.connect()
        if not await client.is_user_authorized():
            raise RuntimeError(
                "Telegram client is not authorized. Please run the app locally to complete the login flow."
            )

        for channel in channels:
            try:
                entity = await client.get_entity(channel)
            except Exception as exc:  # pragma: no cover - dependent on user data
                logger.error("Failed to resolve channel %s: %s", channel, exc)
                continue

            async for msg in client.iter_messages(entity, limit=limit):
                if not msg.message:
                    continue
                rows.append(
                    {
                        "platform": "telegram",
                        "post_id": str(msg.id),
                        "content": msg.message,
                        "url": f"https://t.me/{getattr(entity, 'username', channel)}/{msg.id}",
                        "date": msg.date,
                        "username": getattr(entity, "title", None),
                        "query": channel,
                        "metadata": {
                            "replies": getattr(msg, "replies", None),
                        },
                    }
                )

        await client.disconnect()

    client.loop.run_until_complete(_collect())

    df = pd.DataFrame(rows)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)
    return df


__all__ = ["scrape_x", "scrape_telegram", "ScrapedItem"]
