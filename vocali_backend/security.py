from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from .auth_utils import get_current_user
from .database import get_session
from .models import User

security = HTTPBearer()


async def require_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Return the authenticated user or reject the request with 401."""
    user = await get_current_user(credentials.credentials, session)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user
