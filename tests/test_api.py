from fastapi.testclient import TestClient


def register(
    client: TestClient,
    *,
    slug: str,
    email: str,
    password: str = "strong-password",
) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"{slug.title()} Services",
            "organization_slug": slug,
            "full_name": "Organization Admin",
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_healthcheck(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_web_interface_is_served(client: TestClient) -> None:
    redirect = client.get("/", follow_redirects=False)
    assert redirect.status_code == 307
    assert redirect.headers["location"] == "/app"

    page = client.get("/app")
    assert page.status_code == 200
    assert "DormServices — заявки общежития" in page.text
    assert page.headers["content-security-policy"].startswith("default-src 'self'")

    stylesheet = client.get("/assets/styles.css")
    script = client.get("/assets/app.js")
    assert stylesheet.status_code == 200
    assert script.status_code == 200
    assert "loadDashboard" in script.text


def test_registration_login_and_current_user(client: TestClient) -> None:
    password = "admin-password"
    token = register(client, slug="north-office", email="admin@north.example", password=password)

    me = client.get("/api/v1/users/me", headers=auth_headers(token))
    assert me.status_code == 200
    assert me.json()["email"] == "admin@north.example"
    assert me.json()["role"] == "admin"

    login = client.post(
        "/api/v1/auth/token",
        data={"username": "admin@north.example", "password": password},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_user_can_change_password_and_old_token_is_revoked(client: TestClient) -> None:
    old_password = "old-secure-password"
    new_password = "new-secure-password"
    token = register(
        client,
        slug="password-dorm",
        email="admin@password-dorm.example",
        password=old_password,
    )
    headers = auth_headers(token)

    wrong_password = client.post(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": "wrong-password",
            "new_password": new_password,
        },
    )
    assert wrong_password.status_code == 400

    changed = client.post(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": old_password,
            "new_password": new_password,
        },
    )
    assert changed.status_code == 204

    old_token_request = client.get("/api/v1/users/me", headers=headers)
    assert old_token_request.status_code == 401

    old_login = client.post(
        "/api/v1/auth/token",
        data={"username": "admin@password-dorm.example", "password": old_password},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/token",
        data={"username": "admin@password-dorm.example", "password": new_password},
    )
    assert new_login.status_code == 200


def test_ticket_workflow_and_audit_log(client: TestClient) -> None:
    admin_token = register(client, slug="central-hub", email="admin@central.example")
    admin_headers = auth_headers(admin_token)

    technician_response = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "full_name": "Alex Technician",
            "email": "alex@central.example",
            "password": "technician-password",
            "role": "technician",
        },
    )
    assert technician_response.status_code == 201, technician_response.text
    technician_id = technician_response.json()["id"]

    created = client.post(
        "/api/v1/tickets",
        headers=admin_headers,
        json={
            "title": "Wi-Fi is unavailable",
            "description": "The third floor access point has been offline since 09:00.",
            "category": "internet",
            "location": "Building 2, room 314",
            "priority": "high",
        },
    )
    assert created.status_code == 201, created.text
    ticket = created.json()
    assert ticket["status"] == "new"
    assert ticket["category"] == "internet"
    assert ticket["location"] == "Building 2, room 314"
    assert ticket["version"] == 1

    filtered = client.get(
        "/api/v1/tickets?category=internet&search=room+314",
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    assigned = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=admin_headers,
        json={"assignee_id": technician_id, "expected_version": 1},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"
    assert assigned.json()["version"] == 2

    technician_login = client.post(
        "/api/v1/auth/token",
        data={"username": "alex@central.example", "password": "technician-password"},
    )
    technician_headers = auth_headers(technician_login.json()["access_token"])

    forbidden_close = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=technician_headers,
        json={"status": "closed", "expected_version": 2},
    )
    assert forbidden_close.status_code == 422

    started = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=technician_headers,
        json={"status": "in_progress", "expected_version": 2},
    )
    assert started.status_code == 200, started.text
    assert started.json()["version"] == 3

    comment = client.post(
        f"/api/v1/tickets/{ticket['id']}/comments",
        headers=technician_headers,
        json={"body": "Access point is being replaced."},
    )
    assert comment.status_code == 201, comment.text

    events = client.get(
        f"/api/v1/tickets/{ticket['id']}/events",
        headers=technician_headers,
    )
    assert events.status_code == 200
    assert [event["event_type"] for event in events.json()] == [
        "ticket_created",
        "ticket_updated",
        "ticket_updated",
        "comment_added",
    ]

    stale_update = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        headers=admin_headers,
        json={"priority": "critical", "expected_version": 1},
    )
    assert stale_update.status_code == 409


def test_tenant_isolation_returns_not_found(client: TestClient) -> None:
    first_token = register(client, slug="tenant-one", email="admin@tenant-one.example")
    second_token = register(client, slug="tenant-two", email="admin@tenant-two.example")

    created = client.post(
        "/api/v1/tickets",
        headers=auth_headers(first_token),
        json={
            "title": "Broken projector",
            "description": "Meeting room projector does not turn on.",
        },
    )
    ticket_id = created.json()["id"]

    foreign_read = client.get(
        f"/api/v1/tickets/{ticket_id}",
        headers=auth_headers(second_token),
    )
    assert foreign_read.status_code == 404
