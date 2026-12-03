import traceback

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..models import User
from ..security import require_user
from ..services.playlist_service import build_playlist

router = APIRouter()


class PlaylistRequest(BaseModel):
    prompt: str


@router.post("/playlist")
async def generate_playlist(
    request: PlaylistRequest,
    current_user: User = Depends(require_user),
):
    try:
        return await build_playlist(request.prompt)
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))