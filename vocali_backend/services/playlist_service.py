from .ai_service import parse_playlist_intent
from .spotify_serv import search_tracks
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Playlist

BATCH_SIZE = 10
MAX_PAGES = 15
MAX_TRACK_MS = 10 * 60_000
AVERAGE_TRACK_MS = 3 * 60_000


def to_track(item: dict) -> dict:
    """Convert a Spotify track item to the short track shape the app uses."""
    images = item["album"]["images"]
    return {
        "id": item["id"],
        "name": item["name"],
        "artist": item["artists"][0]["name"],
        "album": item["album"]["name"],
        "duration_ms": item["duration_ms"],
        "preview_url": item.get("preview_url"),
        "image": images[0]["url"] if images else None,
        "uri": item["uri"],
    }


def target_ms(ai_params: dict) -> int:
    """Requested playlist length; falls back to the track count when no duration is given."""
    minutes = ai_params.get("duration_minutes")
    if minutes:
        return int(minutes) * 60_000
    return ai_params.get("tracks_needed", 20) * AVERAGE_TRACK_MS


async def collect_tracks(search_query: str, target: int) -> list[dict]:
    """Page through Spotify results, skipping duplicates and very long tracks, until the target time is filled."""
    tracks = []
    seen_ids = set()
    total_ms = 0
    for page in range(MAX_PAGES):
        result = await search_tracks(search_query, limit=BATCH_SIZE, offset=page * BATCH_SIZE)
        items = result.get("tracks", {}).get("items", [])
        if not items:
            break
        for item in items:
            if item["id"] in seen_ids or item["duration_ms"] > MAX_TRACK_MS:
                continue
            seen_ids.add(item["id"])
            tracks.append(to_track(item))
            total_ms += item["duration_ms"]
            if total_ms >= target:
                return tracks
    return tracks


async def build_playlist(prompt: str) -> dict:
    """Turn a free-form prompt into AI search params and unique Spotify tracks filling the requested time."""
    ai_params = await parse_playlist_intent(prompt)
    search_query = ai_params.get("search_query", prompt)
    tracks = await collect_tracks(search_query, target_ms(ai_params))
    return {"ai_params": ai_params, "tracks": tracks}


def playlist_summary(playlist: Playlist) -> dict:
    """Short playlist info for lists, without the tracks."""
    total_ms = sum(t["duration_ms"] for t in playlist.tracks)
    return {
        "id": playlist.id,
        "title": playlist.title,
        "track_count": len(playlist.tracks),
        "total_minutes": round(total_ms / 60_000),
        "created_at": playlist.created_at.isoformat(),
    }


async def create_playlist(session: AsyncSession, user_id: int, prompt: str) -> dict:
    """Build a playlist from the prompt and save it to the user's library when it has tracks."""
    result = await build_playlist(prompt)
    if not result["tracks"]:
        return {**result, "playlist_id": None}

    playlist = Playlist(user_id=user_id, title=prompt, tracks=result["tracks"])
    session.add(playlist)
    await session.commit()
    return {**result, "playlist_id": playlist.id}