import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from dormservices.models import TicketCategory, TicketPriority, TicketStatus, UserRole


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(ApiModel):
    organization_name: str = Field(min_length=2, max_length=150)
    organization_slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("organization_slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class Token(ApiModel):
    access_token: str
    token_type: str = "bearer"


class OrganizationRead(ApiModel):
    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime


class UserCreate(ApiModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.REQUESTER

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserRead(ApiModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class PasswordChange(ApiModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class TicketCreate(ApiModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=10_000)
    category: TicketCategory = TicketCategory.OTHER
    location: str | None = Field(default=None, max_length=150)
    priority: TicketPriority = TicketPriority.NORMAL


class TicketUpdate(ApiModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=3, max_length=10_000)
    category: TicketCategory | None = None
    location: str | None = Field(default=None, max_length=150)
    priority: TicketPriority | None = None
    status: TicketStatus | None = None
    assignee_id: uuid.UUID | None = None
    expected_version: int | None = Field(default=None, ge=1)


class TicketRead(ApiModel):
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
    items: list[TicketRead]
    total: int
    limit: int
    offset: int


class CommentCreate(ApiModel):
    body: str = Field(min_length=1, max_length=5_000)


class CommentRead(ApiModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    author_id: uuid.UUID
    body: str
    created_at: datetime


class EventRead(ApiModel):
    id: uuid.UUID
    ticket_id: uuid.UUID
    actor_id: uuid.UUID
    event_type: str
    details: dict[str, Any]
    created_at: datetime


class HealthRead(ApiModel):
    status: str
    database: str
