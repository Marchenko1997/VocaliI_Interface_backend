from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI
import uvicorn
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .database import init_db
from .routes.auth import router as auth_router
from .routes.audio import router as audio_router
from .routes.spotify import router as spotify_router
from .routes.ai import router as ai_router
from .routes.voice import router as voice_router
from .mcp_server import mcp, mcp_app
from .routes.playlists import router as playlists_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with mcp.session_manager.run():
        yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")
app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(audio_router, prefix="/audio", tags=["audio"])
app.include_router(spotify_router, prefix="/spotify", tags=["spotify"])
app.include_router(ai_router, prefix="/ai", tags=["ai"])
app.include_router(voice_router, prefix="/voice", tags=["voice"])
app.include_router(playlists_router, prefix="/playlists", tags=["playlists"])
app.mount("/", mcp_app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)