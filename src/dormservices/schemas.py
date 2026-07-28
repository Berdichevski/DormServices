import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from dormservices.models import TicketCategory, TicketPriority, TicketStatus, UserRole


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(ApiModel):
    model_config = ConfigDict(title="Регистрация объекта размещения")

    organization_name: str = Field(
        min_length=2,
        max_length=150,
        title="Название объекта",
    )
    organization_slug: str = Field(
        min_length=2,
        max_length=80,
        pattern=r"^[a-z0-9-]+$",
        title="Короткий идентификатор объекта",
    )
    full_name: str = Field(min_length=2, max_length=150, title="Имя администратора")
    email: EmailStr = Field(title="Электронная почта")
    password: str = Field(min_length=8, max_length=128, title="Пароль")

    @field_validator("organization_slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class Token(ApiModel):
    model_config = ConfigDict(title="Токен доступа")

    access_token: str
    token_type: str = "bearer"


class OrganizationRead(ApiModel):
    model_config = ConfigDict(title="Объект размещения")

    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime


class UserCreate(ApiModel):
    model_config = ConfigDict(title="Создание пользователя")

    full_name: str = Field(min_length=2, max_length=150, title="Имя пользователя")
    email: EmailStr = Field(title="Электронная почта")
    password: str = Field(min_length=8, max_length=128, title="Временный пароль")
    role: UserRole = Field(default=UserRole.REQUESTER, title="Роль")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserRead(ApiModel):
    model_config = ConfigDict(title="Пользователь")

    id: uuid.UUID
    organization_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class PasswordChange(ApiModel):
    model_config = ConfigDict(title="Смена пароля")

    current_password: str = Field(
        min_length=8,
        max_length=128,
        title="Текущий пароль",
    )
    new_password: str = Field(min_length=8, max_length=128, title="Новый пароль")


class TicketCreate(ApiModel):
    model_config = ConfigDict(title="Создание заявки")

    title: str = Field(min_length=3, max_length=200, title="Заголовок")
    description: str = Field(min_length=3, max_length=10_000, title="Описание")
    category: TicketCategory = Field(default=TicketCategory.OTHER, title="Категория")
    location: str | None = Field(default=None, max_length=150, title="Корпус или комната")
    priority: TicketPriority = Field(default=TicketPriority.NORMAL, title="Приоритет")


class TicketUpdate(ApiModel):
    model_config = ConfigDict(title="Изменение заявки")

    title: str | None = Field(default=None, min_length=3, max_length=200, title="Заголовок")
    description: str | None = Field(
        default=None,
        min_length=3,
        max_length=10_000,
        title="Описание",
    )
    category: TicketCategory | None = Field(default=None, title="Категория")
    location: str | None = Field(default=None, max_length=150, title="Корпус или комната")
    priority: TicketPriority | None = Field(default=None, title="Приоритет")
    status: TicketStatus | None = Field(default=None, title="Статус")
    assignee_id: uuid.UUID | None = Field(default=None, title="Идентификатор исполнителя")
    expected_version: int | None = Field(
        default=None,
        ge=1,
        title="Ожидаемая версия заявки",
    )


class TicketRead(ApiModel):
    model_config = ConfigDict(title="Заявка")

    id: uuid.UUID
    organization_id: uuid.UUID
    requester_id: uuid.UUID
    assignee_id: uuid.UUID | None
    title: str
    description: str
    category: TicketCategory
    location: str | None
    priority: TicketPriority
    status: TicketStatus
    version: int
    created_at: datetime
    updated_at: datetime


class TicketPage(ApiModel):
    model_config = ConfigDict(title="Страница заявок")

    items: list[TicketRead]
    total: int
    limit: int
    offset: int


class CommentCreate(ApiModel):
    model_config = ConfigDict(title="Создание комментария")

    body: str = Field(min_length=1, max_length=5_000, title="Текст комментария")


class CommentRead(ApiModel):
    model_config = ConfigDict(title="Комментарий")

    id: uuid.UUID
    ticket_id: uuid.UUID
    author_id: uuid.UUID
    body: str
    created_at: datetime


class EventRead(ApiModel):
    model_config = ConfigDict(title="Событие заявки")

    id: uuid.UUID
    ticket_id: uuid.UUID
    actor_id: uuid.UUID
    event_type: str
    details: dict[str, Any]
    created_at: datetime


class HealthRead(ApiModel):
    model_config = ConfigDict(title="Состояние сервиса")

    status: str
    database: str
