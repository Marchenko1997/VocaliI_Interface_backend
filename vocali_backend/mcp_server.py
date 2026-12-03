from jose import JWTError, jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from sqlalchemy import select

from .auth_utils import ALGORITHM, SECRET_KEY
from .database import async_session
from .models import AudioFile, Playlist, User
from .services import deezer_service, spotify_serv
from .services.playlist_service import create_playlist, playlist_summary, to_track
from mcp.server.transport_security import TransportSecuritySettings


class VocaliTokenVerifier:
    """Accept only `mcp` tokens of active, verified users."""

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        except JWTError:
            return None
        if payload.get("type") != "mcp":
            return None

        async with async_session() as session:
            result = await session.execute(select(User).where(User.email == payload["sub"]))
            user = result.scalar_one_or_none()
        if not user or not user.is_active or not user.is_verified:
            return None

        return AccessToken(
            token=token,
            client_id="vocali",
            scopes=[],
            subject=user.email,
            expires_at=payload["exp"],
        )


mcp = MCPServer(
    "Vocali",
    token_verifier=VocaliTokenVerifier(),
    # The SDK requires issuer_url; it is not used without an OAuth server.
    auth=AuthSettings(issuer_url="http://localhost:8000", resource_server_url=None),
)


async def current_user_id(session) -> int:
    """Id of the user who owns the MCP token of this request."""
    email = get_access_token().subject
    result = await session.execute(select(User.id).where(User.email == email))
    return result.scalar_one()


@mcp.tool()
async def search_tracks(query: str, limit: int = 10) -> list[dict]:
    """Search Spotify tracks by song, artist or mood. Returns up to 10 tracks."""
    result = await spotify_serv.search_tracks(query, limit=limit)
    return [to_track(item) for item in result["tracks"]["items"]]


@mcp.tool()
async def generate_playlist(prompt: str) -> dict:
    """Build a playlist of full-length royalty-free Jamendo tracks from a free-form request, e.g. 'calm jazz for 30 minutes', and save it to the user's Vocali library."""
    async with async_session() as session:
        return await create_playlist(session, await current_user_id(session), prompt)


@mcp.tool()
async def list_playlists() -> list[dict]:
    """List playlists saved in the user's Vocali library, newest first."""
    async with async_session() as session:
        result = await session.execute(
            select(Playlist)
            .where(Playlist.user_id == await current_user_id(session))
            .order_by(Playlist.created_at.desc())
        )
        return [playlist_summary(p) for p in result.scalars()]


@mcp.tool()
async def list_recordings(limit: int = 10) -> list[dict]:
    """List the signed-in user's audio recordings, newest first."""
    email = get_access_token().subject
    async with async_session() as session:
        result = await session.execute(
            select(AudioFile)
            .join(User)
            .where(User.email == email)
            .order_by(AudioFile.uploaded_at.desc())
            .limit(min(limit, 50))
        )
        files = result.scalars().all()

    return [
        {
            "name": f.file_name,
            "duration_seconds": f.duration,
            "size_bytes": f.file_size,
            "format": f.format,
            "uploaded_at": f.uploaded_at.isoformat(),
        }
        for f in files
    ]


@mcp.tool()
async def get_artist_info(name: str) -> dict | None:
    """Get an artist's Deezer fan count, album count, top tracks and similar artists."""
    return await deezer_service.get_artist_info(name)


mcp_app = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    # Host check guards unauthenticated local servers; /mcp requires a bearer token.
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
