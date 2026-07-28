from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from dormservices.api.router import api_router
from dormservices.config import get_settings
from dormservices.database import init_database
from dormservices.logging import configure_logging
from dormservices.middleware import RequestContextMiddleware

settings = get_settings()
configure_logging()
web_directory = Path(__file__).parent / "web"
tags_metadata = [
    {
        "name": "Состояние сервиса",
        "description": "Проверка доступности API и соединения с базой данных.",
    },
    {
        "name": "Аутентификация",
        "description": "Регистрация объекта размещения и вход пользователей.",
    },
    {
        "name": "Пользователи",
        "description": "Профиль, пароль и управление пользователями объекта.",
    },
    {
        "name": "Заявки",
        "description": "Создание, обработка и аудит заявок жителей и гостей.",
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await init_database()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Система заявок для общежитий и гостевых домов.",
    openapi_tags=tags_metadata,
    lifespan=lifespan,
)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix=settings.api_v1_prefix)
app.mount("/assets", StaticFiles(directory=web_directory / "static"), name="assets")


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/app")


@app.get("/app", include_in_schema=False)
async def web_app() -> FileResponse:
    return FileResponse(web_directory / "index.html")
