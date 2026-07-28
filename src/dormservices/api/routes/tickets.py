import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from dormservices.database import get_session
from dormservices.dependencies import get_current_user
from dormservices.models import (
    Ticket,
    TicketCategory,
    TicketComment,
    TicketEvent,
    TicketPriority,
    TicketStatus,
    User,
    UserRole,
)
from dormservices.schemas import (
    CommentCreate,
    CommentRead,
    EventRead,
    TicketCreate,
    TicketPage,
    TicketRead,
    TicketUpdate,
)

router = APIRouter(prefix="/tickets", tags=["Заявки"])
CurrentUser = Annotated[User, Depends(get_current_user)]
Session = Annotated[AsyncSession, Depends(get_session)]

MANAGER_ROLES = {UserRole.ADMIN, UserRole.DISPATCHER}
ASSIGNEE_ROLES = {UserRole.ADMIN, UserRole.DISPATCHER, UserRole.TECHNICIAN}
STATUS_TRANSITIONS = {
    TicketStatus.NEW: {TicketStatus.ASSIGNED, TicketStatus.CLOSED},
    TicketStatus.ASSIGNED: {
        TicketStatus.NEW,
        TicketStatus.IN_PROGRESS,
        TicketStatus.CLOSED,
    },
    TicketStatus.IN_PROGRESS: {TicketStatus.ASSIGNED, TicketStatus.RESOLVED},
    TicketStatus.RESOLVED: {TicketStatus.IN_PROGRESS, TicketStatus.CLOSED},
    TicketStatus.CLOSED: {TicketStatus.NEW},
}
TECHNICIAN_TRANSITIONS = {
    TicketStatus.ASSIGNED: {TicketStatus.IN_PROGRESS},
    TicketStatus.IN_PROGRESS: {TicketStatus.RESOLVED},
}


def visibility_conditions(user: User) -> list[Any]:
    conditions: list[Any] = [Ticket.organization_id == user.organization_id]
    if user.role == UserRole.REQUESTER:
        conditions.append(Ticket.requester_id == user.id)
    elif user.role == UserRole.TECHNICIAN:
        conditions.append(Ticket.assignee_id == user.id)
    return conditions


async def visible_ticket(
    ticket_id: uuid.UUID,
    user: User,
    session: AsyncSession,
) -> Ticket:
    ticket = await session.scalar(
        select(Ticket).where(Ticket.id == ticket_id, *visibility_conditions(user))
    )
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Заявка не найдена",
        )
    return ticket


def json_value(value: Any) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value)
    if hasattr(value, "value"):
        return value.value
    return value


@router.post(
    "",
    response_model=TicketRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создать заявку",
)
async def create_ticket(
    data: TicketCreate,
    current_user: CurrentUser,
    session: Session,
) -> Ticket:
    ticket = Ticket(
        organization_id=current_user.organization_id,
        requester_id=current_user.id,
        title=data.title,
        description=data.description,
        category=data.category,
        location=data.location,
        priority=data.priority,
    )
    session.add(ticket)
    await session.flush()
    session.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_id=current_user.id,
            event_type="ticket_created",
            details={
                "priority": data.priority.value,
                "category": data.category.value,
                "location": data.location,
            },
        )
    )
    await session.commit()
    await session.refresh(ticket)
    return ticket


@router.get("", response_model=TicketPage, summary="Получить список заявок")
async def list_tickets(
    current_user: CurrentUser,
    session: Session,
    ticket_status: Annotated[TicketStatus | None, Query(alias="status")] = None,
    priority: TicketPriority | None = None,
    category: TicketCategory | None = None,
    assignee_id: uuid.UUID | None = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TicketPage:
    conditions = visibility_conditions(current_user)
    if ticket_status:
        conditions.append(Ticket.status == ticket_status)
    if priority:
        conditions.append(Ticket.priority == priority)
    if category:
        conditions.append(Ticket.category == category)
    if assignee_id:
        conditions.append(Ticket.assignee_id == assignee_id)
    if search:
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Ticket.title.ilike(pattern),
                Ticket.description.ilike(pattern),
                Ticket.location.ilike(pattern),
            )
        )

    total = await session.scalar(select(func.count()).select_from(Ticket).where(*conditions))
    tickets = await session.scalars(
        select(Ticket)
        .where(*conditions)
        .order_by(Ticket.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return TicketPage(items=list(tickets), total=total or 0, limit=limit, offset=offset)


@router.get("/{ticket_id}", response_model=TicketRead, summary="Получить заявку")
async def read_ticket(
    ticket_id: uuid.UUID,
    current_user: CurrentUser,
    session: Session,
) -> Ticket:
    return await visible_ticket(ticket_id, current_user, session)


@router.patch("/{ticket_id}", response_model=TicketRead, summary="Обновить заявку")
async def update_ticket(
    ticket_id: uuid.UUID,
    data: TicketUpdate,
    current_user: CurrentUser,
    session: Session,
) -> Ticket:
    ticket = await visible_ticket(ticket_id, current_user, session)
    updates = data.model_dump(exclude_unset=True)
    expected_version = updates.pop("expected_version", None)

    if expected_version is not None and ticket.version != expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Заявка изменилась; текущая версия — {ticket.version}",
        )
    if not updates:
        return ticket

    required_fields = {"title", "description", "category", "priority", "status"}
    if any(updates.get(field, object()) is None for field in required_fields if field in updates):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Обязательные поля заявки не могут иметь значение null",
        )

    changed_fields = set(updates)
    if current_user.role in MANAGER_ROLES:
        pass
    elif current_user.role == UserRole.TECHNICIAN:
        if ticket.assignee_id != current_user.id or not changed_fields <= {"status"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Исполнитель может менять только статус назначенной ему заявки",
            )
    elif (
        ticket.requester_id == current_user.id
        and ticket.status == TicketStatus.NEW
        and changed_fields <= {"title", "description", "category", "location", "priority"}
    ):
        pass
    elif (
        ticket.requester_id == current_user.id
        and ticket.status == TicketStatus.RESOLVED
        and updates == {"status": TicketStatus.CLOSED}
    ):
        pass
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Нельзя изменить эту заявку в её текущем состоянии",
        )

    if "assignee_id" in updates and updates["assignee_id"] is not None:
        assignee = await session.scalar(
            select(User).where(
                User.id == updates["assignee_id"],
                User.organization_id == current_user.organization_id,
                User.is_active.is_(True),
            )
        )
        if assignee is None or assignee.role not in ASSIGNEE_ROLES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Исполнитель должен быть активным сотрудником этого объекта",
            )

    requested_status = updates.get("status")
    if "assignee_id" in updates and requested_status is None:
        if updates["assignee_id"] is not None and ticket.status == TicketStatus.NEW:
            updates["status"] = TicketStatus.ASSIGNED
        elif updates["assignee_id"] is None and ticket.status == TicketStatus.ASSIGNED:
            updates["status"] = TicketStatus.NEW

    new_status = updates.get("status")
    if new_status is not None and new_status != ticket.status:
        if new_status not in STATUS_TRANSITIONS[ticket.status]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Нельзя перевести заявку из статуса {ticket.status.value} "
                    f"в статус {new_status.value}"
                ),
            )
        if (
            current_user.role == UserRole.TECHNICIAN
            and new_status not in TECHNICIAN_TRANSITIONS.get(ticket.status, set())
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Исполнитель может только начать или завершить назначенную работу",
            )

    final_assignee = updates.get("assignee_id", ticket.assignee_id)
    final_status = updates.get("status", ticket.status)
    if final_status in {TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS} and final_assignee is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Для статуса {final_status.value} необходимо назначить исполнителя",
        )

    changes: dict[str, dict[str, Any]] = {}
    for field, new_value in updates.items():
        old_value = getattr(ticket, field)
        if old_value != new_value:
            changes[field] = {
                "from": json_value(old_value),
                "to": json_value(new_value),
            }
            setattr(ticket, field, new_value)

    if not changes:
        return ticket

    session.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_id=current_user.id,
            event_type="ticket_updated",
            details={"changes": changes},
        )
    )
    try:
        await session.commit()
    except StaleDataError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Заявка была изменена другим запросом",
        ) from None

    await session.refresh(ticket)
    return ticket


@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Добавить комментарий",
)
async def add_comment(
    ticket_id: uuid.UUID,
    data: CommentCreate,
    current_user: CurrentUser,
    session: Session,
) -> TicketComment:
    ticket = await visible_ticket(ticket_id, current_user, session)
    comment = TicketComment(ticket_id=ticket.id, author_id=current_user.id, body=data.body)
    session.add(comment)
    await session.flush()
    session.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_id=current_user.id,
            event_type="comment_added",
            details={"comment_id": str(comment.id)},
        )
    )
    await session.commit()
    await session.refresh(comment)
    return comment


@router.get(
    "/{ticket_id}/comments",
    response_model=list[CommentRead],
    summary="Получить комментарии",
)
async def list_comments(
    ticket_id: uuid.UUID,
    current_user: CurrentUser,
    session: Session,
) -> list[TicketComment]:
    ticket = await visible_ticket(ticket_id, current_user, session)
    comments = await session.scalars(
        select(TicketComment)
        .where(TicketComment.ticket_id == ticket.id)
        .order_by(TicketComment.created_at)
    )
    return list(comments)


@router.get(
    "/{ticket_id}/events",
    response_model=list[EventRead],
    summary="Получить историю заявки",
)
async def list_events(
    ticket_id: uuid.UUID,
    current_user: CurrentUser,
    session: Session,
) -> list[TicketEvent]:
    ticket = await visible_ticket(ticket_id, current_user, session)
    events = await session.scalars(
        select(TicketEvent)
        .where(TicketEvent.ticket_id == ticket.id)
        .order_by(TicketEvent.created_at)
    )
    return list(events)
