from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from pydantic import BaseModel
from ..models import User
from ..rate_limit import check_rate_limit
from ..security import require_user
from ..services.whisper_service import transcribe_audio
from ..services.vocali_agent import run_agent

router = APIRouter()

AGENT_LIMIT_PER_MINUTE = 20
TRANSCRIBE_LIMIT_PER_MINUTE = 30


class AppState(BaseModel):
    playing: str | None = None
    recording: bool = False
    mood: str | None = None


class AgentRequest(BaseModel):
    text: str
    state: AppState = AppState()


@router.post("/agent")
async def voice_agent(request: AgentRequest, user: User = Depends(require_user)):
    """Turn a free-form voice phrase into a list of app actions."""
    check_rate_limit(f"agent:{user.id}", AGENT_LIMIT_PER_MINUTE)
    actions, reply = await run_agent(request.text, request.state.model_dump())
    return {"actions": actions, "reply": reply}


@router.post("/transcribe")
async def transcribe_voice_command(
    audio: UploadFile = File(...),
    user: User = Depends(require_user),
):
    check_rate_limit(f"transcribe:{user.id}", TRANSCRIBE_LIMIT_PER_MINUTE)
    audio_bytes = await audio.read()

    if len(audio_bytes) < 5000:
        return {"text": ""}

    try:
        text = await transcribe_audio(audio_bytes, audio.filename or "audio.webm")
        return {"text": text}
    except Exception as e:
        print(f"Transcription error (non-fatal): {e}")

        return {"text": ""}
