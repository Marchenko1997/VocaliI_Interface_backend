from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models import Playlist, User
from ..security import require_user
from ..services.playlist_service import playlist_summary

router = APIRouter()


async def get_own_playlist(playlist_id: int, user: User, session: AsyncSession) -> Playlist:
    """Load a playlist of this user or answer 404."""
    playlist = await session.get(Playlist, playlist_id)
    if not playlist or playlist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Playlist not found")
    return playlist


@router.get("")
async def list_playlists(
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    result = await session.execute(
        select(Playlist).where(Playlist.user_id == user.id).order_by(Playlist.created_at.desc())
    )
    return [playlist_summary(p) for p in result.scalars()]


@router.get("/{playlist_id}")
async def get_playlist(
    playlist_id: int,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    playlist = await get_own_playlist(playlist_id, user, session)
    return {**playlist_summary(playlist), "tracks": playlist.tracks}


@router.delete("/{playlist_id}")
async def delete_playlist(
    playlist_id: int,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    playlist = await get_own_playlist(playlist_id, user, session)
    await session.delete(playlist)
    await session.commit()
    return {"message": "Playlist deleted"}