from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from dormservices.database import get_session
from dormservices.schemas import HealthRead

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead)
async def healthcheck(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> HealthRead:
    await session.execute(text("SELECT 1"))
    return HealthRead(status="ok", database="ok")
