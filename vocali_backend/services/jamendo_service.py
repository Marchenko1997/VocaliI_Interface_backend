import os

import httpx

JAMENDO = "https://api.jamendo.com/v3.0"
CLIENT_ID = os.getenv("JAMENDO_CLIENT_ID")
PAGE_SIZE = 50


def to_track(item: dict) -> dict:
    """Convert a Jamendo track to the app's track shape, with a full-length stream URL."""
    return {
        "id": f"jamendo-{item['id']}",
        "name": item["name"],
        "artist": item["artist_name"],
        "album": item["album_name"],
        "duration_ms": item["duration"] * 1000,
        "preview_url": None,
        "image": item["image"] or item["album_image"] or None,
        "uri": item["shareurl"],
        "stream_url": item["audio"],
        "source": "jamendo",
        "license_url": item["license_ccurl"],
    }


async def search_tracks(tags: list[str], offset: int = 0) -> list[dict]:
    """Most popular Jamendo tracks matching the tags (genres, instruments, moods)."""
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(
            f"{JAMENDO}/tracks/",
            params={
                "client_id": CLIENT_ID,
                "format": "json",
                "limit": PAGE_SIZE,
                "offset": offset,
                "tags": " ".join(tags),
                "audioformat": "mp32",
                "order": "popularity_total",
            },
        )
    res.raise_for_status()
    return [to_track(item) for item in res.json()["results"]]
