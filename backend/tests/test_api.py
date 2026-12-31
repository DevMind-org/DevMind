"""API tests for health, authentication, and project CRUD."""

from httpx import AsyncClient


async def register_and_login(client: AsyncClient, email: str = "developer@example.com") -> str:
    """Register a test user and return a bearer token."""
    response = await client.post(
        "/auth/register",
        json={"email": email, "password": "secure-test-password"},
    )
    assert response.status_code == 201
    assert "password_hash" not in response.json()

    response = await client.post(
        "/auth/login",
        json={"email": email, "password": "secure-test-password"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


async def test_health_returns_ok(client: AsyncClient) -> None:
    """The health endpoint responds without authentication."""
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_project_crud_requires_auth_and_scopes_owner(client: AsyncClient) -> None:
    """Users can create, list, and read only their own projects."""
    unauthorized = await client.get("/projects")
    assert unauthorized.status_code == 401

    token = await register_and_login(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = await client.post(
        "/projects",
        json={"name": "Example", "repo_url": "https://github.com/example/repo"},
        headers=headers,
    )
    assert created.status_code == 201
    project = created.json()
    assert project["name"] == "Example"
    assert project["repo_url"] == "https://github.com/example/repo"

    listed = await client.get("/projects", headers=headers)
    assert [item["id"] for item in listed.json()] == [project["id"]]

    read = await client.get(f"/projects/{project['id']}", headers=headers)
    assert read.status_code == 200
    assert read.json()["id"] == project["id"]

    other_token = await register_and_login(client, "other@example.com")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    hidden_project = await client.get(f"/projects/{project['id']}", headers=other_headers)
    assert hidden_project.status_code == 404

    missing = await client.get("/projects/00000000-0000-0000-0000-000000000000", headers=headers)
    assert missing.status_code == 404

    invalid_id = await client.get("/projects/not-a-uuid", headers=headers)
    assert invalid_id.status_code == 422


async def test_auth_register_login_and_validation(client: AsyncClient) -> None:
    """Registration hashes passwords, login returns a token, and invalid auth fails."""
    short_password = await client.post(
        "/auth/register",
        json={"email": "weak@example.com", "password": "short"},
    )
    assert short_password.status_code == 422

    token = await register_and_login(client)
    assert token

    duplicate = await client.post(
        "/auth/register",
        json={"email": "developer@example.com", "password": "secure-test-password"},
    )
    assert duplicate.status_code == 409

    invalid_login = await client.post(
        "/auth/login",
        json={"email": "developer@example.com", "password": "wrong-password"},
    )
    assert invalid_login.status_code == 401


async def test_current_user_is_scoped_to_jwt(client: AsyncClient) -> None:
    assert (await client.get("/auth/me")).status_code == 401
    invalid = await client.get("/auth/me", headers={"Authorization": "Bearer invalid"})
    assert invalid.status_code == 401
    accounts = {}
    for email in ("one@example.com", "two@example.com"):
        token = await register_and_login(client, email)
        response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert set(response.json()) == {"id", "email"}
        assert response.json()["email"] == email
        accounts[email] = response.json()["id"]
    assert len(set(accounts.values())) == 2
