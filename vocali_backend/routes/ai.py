import traceback

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models import User
from ..security import require_user
from ..services.playlist_service import create_playlist

router = APIRouter()


class PlaylistRequest(BaseModel):
    prompt: str


@router.post("/playlist")
async def generate_playlist(
    request: PlaylistRequest,
    current_user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    try:
        return await create_playlist(session, current_user.id, request.prompt)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))