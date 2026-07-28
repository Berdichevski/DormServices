from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from dormservices.database import get_session
from dormservices.dependencies import get_current_user, require_roles
from dormservices.models import Organization, User, UserRole
from dormservices.schemas import OrganizationRead, PasswordChange, UserCreate, UserRead
from dormservices.security import hash_password, verify_password

router = APIRouter(prefix="/users", tags=["Пользователи"])
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminOrDispatcher = Annotated[
    User,
    Depends(require_roles(UserRole.ADMIN, UserRole.DISPATCHER)),
]
AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
Session = Annotated[AsyncSession, Depends(get_session)]


@router.get("/me", response_model=UserRead, summary="Получить текущего пользователя")
async def read_current_user(user: CurrentUser) -> User:
    return user


@router.post(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Сменить пароль",
    description="После смены пароля все ранее выданные пользователю токены перестают действовать.",
)
async def change_password(
    data: PasswordChange,
    current_user: CurrentUser,
    session: Session,
) -> None:
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Текущий пароль указан неверно",
        )
    if verify_password(data.new_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Новый пароль должен отличаться от текущего",
        )

    current_user.hashed_password = hash_password(data.new_password)
    current_user.auth_version += 1
    await session.commit()


@router.get(
    "/organization",
    response_model=OrganizationRead,
    summary="Получить текущий объект размещения",
)
async def read_current_organization(
    user: CurrentUser,
    session: Session,
) -> Organization:
    organization = await session.get(Organization, user.organization_id)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Объект размещения не найден",
        )
    return organization


@router.get("", response_model=list[UserRead], summary="Получить пользователей объекта")
async def list_users(
    current_user: AdminOrDispatcher,
    session: Session,
) -> list[User]:
    result = await session.scalars(
        select(User)
        .where(User.organization_id == current_user.organization_id)
        .order_by(User.created_at)
    )
    return list(result)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать пользователя",
)
async def create_user(
    data: UserCreate,
    current_user: AdminUser,
    session: Session,
) -> User:
    if await session.scalar(select(User.id).where(User.email == data.email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с такой почтой уже существует",
        )

    user = User(
        organization_id=current_user.organization_id,
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
    )
    session.add(user)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с такой почтой уже существует",
        ) from None

    await session.refresh(user)
    return user
