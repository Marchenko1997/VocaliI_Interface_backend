import asyncio

import httpx

DEEZER = "https://api.deezer.com"


async def deezer(client: httpx.AsyncClient, path: str, **params) -> dict:
    """GET a Deezer API path and return the JSON body."""
    res = await client.get(f"{DEEZER}{path}", params=params)
    res.raise_for_status()
    return res.json()


async def get_artist_info(name: str) -> dict | None:
    """Find an artist on Deezer and return fans, top tracks and similar artists."""
    async with httpx.AsyncClient(timeout=15) as client:
        found = (await deezer(client, "/search/artist", q=name, limit=1)).get("data", [])
        if not found:
            return None
        artist_id = found[0]["id"]
        artist, top, related = await asyncio.gather(
            deezer(client, f"/artist/{artist_id}"),
            deezer(client, f"/artist/{artist_id}/top", limit=5),
            deezer(client, f"/artist/{artist_id}/related", limit=5),
        )

    return {
        "name": artist["name"],
        "fans": artist["nb_fan"],
        "albums": artist["nb_album"],
        "link": artist["link"],
        "top_tracks": [t["title"] for t in top["data"]],
        "similar_artists": [a["name"] for a in related["data"]],
    }
