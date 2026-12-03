from .ai_service import parse_playlist_intent
from .spotify_serv import search_tracks

BATCH_SIZE = 10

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


async def build_playlist(prompt: str) -> dict:
    """Turn a free-form prompt into AI search params and real Spotify tracks."""
    ai_params = await parse_playlist_intent(prompt)
    tracks_needed = ai_params.get("tracks_needed", 20)
    search_query = ai_params.get("search_query", prompt)

    tracks = []
    offset = 0
    while len(tracks) < tracks_needed:
        result = await search_tracks(search_query, limit=BATCH_SIZE, offset=offset)
        items = result.get("tracks", {}).get("items", [])
        if not items:
            break
        tracks.extend(to_track(item) for item in items)
        offset += BATCH_SIZE

    return {"ai_params": ai_params, "tracks": tracks[:tracks_needed]}
