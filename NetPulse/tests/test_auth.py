from collections.abc import Generator
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import CORS_ORIGINS, JWT_ALGORITHM, JWT_SECRET_KEY
from app.db.models import UserRow
from app.main import app
from app.security import create_access_token, hash_password, verify_password
from scripts.seed_users import seed_demo_users


TEST_PASSWORD = "netpulse-test-credentials"
DEVICE = {
    "device_id": "AUTH-RTR-001",
    "name": "Auth test router",
    "device_type": "router",
    "ip_address": "192.0.2.10",
    "status": "online",
}


@pytest.fixture
def client(api_session_factory) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def test_password_hash():
    return hash_password(TEST_PASSWORD)


@pytest.fixture
def accounts(api_session_factory, test_password_hash):
    with api_session_factory.begin() as session:
        account_by_role = {
            role: UserRow(username=role, role=role, hashed_password=test_password_hash)
            for role in ("admin", "viewer")
        }
        session.add_all(account_by_role.values())
    return account_by_role


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def assert_unauthorized(response):
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json() == {"detail": "Invalid credentials"}


def test_unique_username_and_constrained_role(api_session_factory, test_password_hash):
    with api_session_factory.begin() as session:
        session.add(UserRow(username="admin", hashed_password=test_password_hash, role="admin"))
    with pytest.raises(IntegrityError), api_session_factory.begin() as session:
        session.add(UserRow(username="admin", hashed_password=test_password_hash, role="viewer"))
    with pytest.raises(IntegrityError), api_session_factory.begin() as session:
        session.add(UserRow(username="other", hashed_password=test_password_hash, role="owner"))


@pytest.mark.parametrize("role", ["admin", "viewer"])
def test_login_and_safe_profile(client, accounts, role):
    response = client.post("/auth/login", json={"username": role, "password": TEST_PASSWORD})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    token = response.json()
    assert set(token) == {"access_token", "token_type"}
    assert token["token_type"] == "bearer"
    claims = jwt.decode(token["access_token"], JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    assert claims == {"sub": accounts[role].id, "iat": claims["iat"], "exp": claims["iat"] + 1800}

    response = client.get("/auth/me", headers=auth_headers(token["access_token"]))
    assert response.status_code == 200
    assert response.json() == {
        "username": role,
        "role": role,
        "is_active": True,
        "created_at": accounts[role].created_at.isoformat().replace("+00:00", "Z"),
    }


@pytest.mark.parametrize(
    ("username", "password"), [("missing", TEST_PASSWORD), ("admin", "wrong-password")]
)
def test_bad_credentials_are_generic(client, accounts, username, password):
    assert_unauthorized(client.post("/auth/login", json={"username": username, "password": password}))


def test_malformed_password_hash_fails_safely(client, api_session_factory, accounts):
    with api_session_factory.begin() as session:
        user = session.get(UserRow, accounts["admin"].id)
        user.hashed_password = "$argon2id$invalid"
    assert_unauthorized(
        client.post("/auth/login", json={"username": "admin", "password": TEST_PASSWORD})
    )


@pytest.mark.parametrize("case", ["missing", "malformed", "expired", "tampered", "missing-claim"])
def test_invalid_tokens_rejected(client, accounts, case):
    user = accounts["viewer"]
    now = datetime.now(timezone.utc)
    if case == "missing":
        headers = {}
    elif case == "malformed":
        headers = auth_headers("invalid-token")
    elif case == "expired":
        headers = auth_headers(
            jwt.encode(
                {"sub": user.id, "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)},
                JWT_SECRET_KEY,
                algorithm=JWT_ALGORITHM,
            )
        )
    elif case == "tampered":
        content, signature = create_access_token(user.id).rsplit(".", 1)
        changed_character = "A" if signature[0] != "A" else "B"
        headers = auth_headers(f"{content}.{changed_character}{signature[1:]}")
    else:
        headers = auth_headers(
            jwt.encode({"sub": user.id, "iat": now}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
        )
    assert_unauthorized(client.get("/auth/me", headers=headers))
    assert_unauthorized(client.get("/devices", headers=headers))


def test_inactive_or_deleted_accounts_cannot_use_old_tokens(client, api_session_factory, accounts):
    account = accounts["admin"]
    headers = auth_headers(create_access_token(account.id))
    assert client.get("/auth/me", headers=headers).status_code == 200
    with api_session_factory.begin() as session:
        session.get(UserRow, account.id).is_active = False
    assert_unauthorized(client.get("/auth/me", headers=headers))
    assert_unauthorized(
        client.post("/auth/login", json={"username": "admin", "password": TEST_PASSWORD})
    )

    with api_session_factory.begin() as session:
        session.delete(session.get(UserRow, account.id))
    with api_session_factory.begin() as session:
        session.add(UserRow(username="admin", role="admin", hashed_password=account.hashed_password))
    assert_unauthorized(client.get("/auth/me", headers=headers))


def test_roles_and_read_only_probe(client, api_session_factory, accounts):
    viewer = auth_headers(create_access_token(accounts["viewer"].id))
    admin = auth_headers(create_access_token(accounts["admin"].id))
    device_path = f"/devices/{DEVICE['device_id']}"

    assert client.get("/health").status_code == 200
    assert client.get("/docs").status_code == 200
    assert_unauthorized(client.post("/devices", json=DEVICE))
    assert client.post("/devices", headers=viewer, json=DEVICE).status_code == 403
    assert client.post("/devices", headers=admin, json=DEVICE).status_code == 201
    response = client.patch(f"{device_path}/status", headers=viewer, json={"status": "offline"})
    assert response.status_code == 403

    protected_reads = (
        "/devices",
        "/devices/summary",
        device_path,
        f"{device_path}/probe",
        "/alerts",
        "/analytics/devices",
    )
    for path in protected_reads:
        assert_unauthorized(client.get(path))
        assert client.get(path, headers=viewer).status_code == 200
    assert client.get("/alerts", headers=viewer).json() == []
    assert client.get(device_path, headers=viewer).json()["status"] == "online"

    response = client.patch(f"{device_path}/status", headers=admin, json={"status": "offline"})
    assert response.status_code == 200
    assert len(client.get("/alerts", headers=viewer).json()) == 1

    with api_session_factory.begin() as session:
        session.get(UserRow, accounts["admin"].id).role = "viewer"
    response = client.patch(f"{device_path}/status", headers=admin, json={"status": "online"})
    assert response.status_code == 403


def test_invalid_login_body_excludes_secrets(client):
    fake_secret = "DEMO-SECRET-DO-NOT-LOG"
    response = client.post("/auth/login", json={"username": "admin", "password": {"raw": fake_secret}})
    assert response.status_code == 422
    assert fake_secret not in response.text
    assert set(response.json()["detail"][0]) == {"type", "loc", "msg"}


def test_security_headers_and_cors(client):
    denied = client.get("/devices")
    assert_unauthorized(denied)
    assert denied.headers["X-Content-Type-Options"] == "nosniff"
    assert denied.headers["X-Frame-Options"] == "DENY"
    assert denied.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    for origin in (*CORS_ORIGINS, "https://unconfigured.example.invalid"):
        preflight = client.options(
            "/devices",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type,x-request-id",
            },
        )
        if origin in CORS_ORIGINS:
            assert preflight.status_code == 200
            assert preflight.headers["Access-Control-Allow-Origin"] == origin
        else:
            assert preflight.status_code == 400
            assert "Access-Control-Allow-Origin" not in preflight.headers


def test_demo_seed_is_repeatable_and_does_not_overwrite_passwords(api_session_factory):
    with pytest.raises(ValueError, match="DEMO_VIEWER_PASSWORD"), api_session_factory.begin() as session:
        seed_demo_users(session, admin_password=TEST_PASSWORD, viewer_password=None)
    with api_session_factory.begin() as session:
        assert list(session.scalars(select(UserRow))) == []
        inserted = seed_demo_users(session, admin_password=TEST_PASSWORD, viewer_password=TEST_PASSWORD)
        assert inserted == (2, 0)
    with api_session_factory.begin() as session:
        skipped = seed_demo_users(session, admin_password="different-password", viewer_password=None)
        assert skipped == (0, 2)
        users = list(session.scalars(select(UserRow).order_by(UserRow.username)))
        assert [(user.username, user.role, user.is_active) for user in users] == [
            ("admin", "admin", True),
            ("viewer", "viewer", True),
        ]
        assert all(user.hashed_password.startswith("$argon2id$") for user in users)
        assert all(verify_password(TEST_PASSWORD, user.hashed_password) for user in users)
