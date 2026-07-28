from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from dormservices.database import get_session
from dormservices.models import Organization, User, UserRole
from dormservices.schemas import RegisterRequest, Token
from dormservices.security import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["Аутентификация"])


@router.post(
    "/register",
    response_model=Token,
    status_code=status.HTTP_201_CREATED,
    summary="Зарегистрировать объект размещения",
)
async def register(
    data: RegisterRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Token:
    conflict = await session.scalar(
        select(Organization.id).where(Organization.slug == data.organization_slug)
    )
    existing_user = await session.scalar(select(User.id).where(User.email == data.email))
    if conflict or existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Объект с таким идентификатором или пользователь с такой почтой уже существует",
        )

    organization = Organization(name=data.organization_name, slug=data.organization_slug)
    session.add(organization)
    await session.flush()

    user = User(
        organization_id=organization.id,
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=UserRole.ADMIN,
    )
    session.add(user)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Объект с таким идентификатором или пользователь с такой почтой уже существует",
        ) from None

    return Token(access_token=create_access_token(user.id, user.auth_version))


@router.post("/token", response_model=Token, summary="Войти в систему")
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Token:
    email = form.username.strip().lower()
    user = await session.scalar(select(User).where(User.email == email))

    if user is None:
        verify_dummy_password(form.password)
    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверная почта или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Учётная запись пользователя отключена",
        )

    return Token(access_token=create_access_token(user.id, user.auth_version))
