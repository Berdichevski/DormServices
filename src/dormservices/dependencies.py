from collections.abc import Callable, Coroutine
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from dormservices.config import get_settings
from dormservices.database import get_session
from dormservices.models import User, UserRole
from dormservices.security import decode_access_token

settings = get_settings()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/token")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        user_id, token_version = decode_access_token(token)
    except (jwt.InvalidTokenError, ValueError):
        raise credentials_error from None

    user = await session.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active or user.auth_version != token_version:
        raise credentials_error
    return user


RoleDependency = Callable[..., Coroutine[Any, Any, User]]


def require_roles(*roles: UserRole) -> RoleDependency:
    async def role_checker(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return role_checker
