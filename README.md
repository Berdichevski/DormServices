# DormServices

DormServices — система заявок для общежитий и гостевых домов. Жители и гости сообщают о бытовых
проблемах, администрация назначает исполнителей, а вся работа сохраняется в прозрачной истории.
Проект демонстрирует production-style подход к Python backend, а не только базовый CRUD.

## Implemented

- FastAPI and fully typed request/response schemas
- asynchronous SQLAlchemy 2 data access
- PostgreSQL in Docker and SQLite for zero-configuration development
- JWT authentication with Argon2 password hashing
- безопасная смена пароля с отзывом ранее выданных токенов
- изоляция общежитий и гостевых домов и role-based access control
- ticket assignment and controlled status transitions
- категории проблем и расположение: корпус, этаж или комната
- filtering, search, pagination, comments, and an audit event log
- optimistic locking through ticket versions
- Alembic migrations
- JSON request logs with correlation IDs
- API and integration tests
- GitHub Actions quality pipeline
- generated OpenAPI documentation
- responsive Russian-language web interface

## Roles

| Role | Access |
| --- | --- |
| `admin` | Пользователи объекта и все заявки |
| `dispatcher` | Все заявки объекта и назначение исполнителей |
| `technician` | Назначенные заявки и изменение их статуса |
| `requester` | Создание и просмотр собственных заявок |

Ресурсы другого объекта возвращают `404 Not Found`, не раскрывая существование чужих данных.

## Quick start with Docker

```bash
docker compose up --build
```

Open:

- Web interface: <http://localhost:8000/app>
- Swagger UI: <http://localhost:8000/docs>
- ReDoc: <http://localhost:8000/redoc>
- Health check: <http://localhost:8000/api/v1/health>

The API container waits for PostgreSQL, applies Alembic migrations, and then starts Uvicorn.

## Local development

Python 3.12 or newer is required.

```bash
python -m venv .venv
```

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install ".[dev]"
Copy-Item .env.example .env
uvicorn --app-dir src dormservices.main:app --reload
```

The default `.env.example` uses SQLite and creates tables on startup. For a production-style local
setup, use Docker and PostgreSQL instead.

## Tests and quality checks

```bash
pytest --cov=dormservices
ruff check .
ruff format --check .
```

## First API flow

1. Откройте `/app` и создайте объект размещения и первого администратора.
2. Добавьте исполнителя, коменданта или аккаунт жителя.
3. Создайте заявку, указав категорию проблемы и корпус/комнату.
4. Назначьте исполнителя и переведите заявку в работу.
5. Используйте комментарии и историю для фиксации действий.
6. Любой пользователь может сменить пароль через кнопку «Сменить пароль».

Ready-to-run requests are available in [`docs/api-examples.http`](docs/api-examples.http). Design
decisions are documented in [`docs/architecture.md`](docs/architecture.md).

## Roadmap

- SLA deadlines and Celery/Dramatiq background checks
- transactional outbox and reliable email notifications
- S3/MinIO attachments
- Redis rate limiting and caching
- Prometheus metrics and OpenTelemetry traces
- invitation links and password reset
- deployment workflow and load tests
