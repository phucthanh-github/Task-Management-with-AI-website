import asyncio
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from google.auth.exceptions import TransportError
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ServerSelectionTimeoutError

from app.auth import get_password_hash
from app.config import settings
from app.database import db_helper, init_indexes
from app.limiter import limiter
from app.main import app
from app.routers.google import id_token
from app.utils import utc_now

CLIENT_ID = "123-test.apps.googleusercontent.com"
LOGIN = "/api/auth/google-login"
TOKEN = {"token": "fixture-id-token"}
EMAIL = "member@gmail.com"


@pytest.fixture(autouse=True)
def google(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", CLIENT_ID)
    monkeypatch.setattr(db_helper, "db", MagicMock())
    verify = MagicMock(return_value={
        "iss": "https://accounts.google.com", "aud": CLIENT_ID,
        "sub": "google-user-1", "email": EMAIL.upper(), "email_verified": True,
    })
    monkeypatch.setattr(id_token, "verify_oauth2_token", verify)
    limiter.reset()
    yield verify
    limiter.reset()


def test_missing_google_config(monkeypatch, google):
    client = TestClient(app)
    assert client.get("/api/auth/google-config").json() == {"client_id": CLIENT_ID}
    for value in ("", "your_google_client_id_here"):
        monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", value)
        assert client.get("/api/auth/google-config").json() == {"client_id": None}
        assert client.post(LOGIN, json=TOKEN).status_code == 503
    google.assert_not_called()


@pytest.mark.parametrize("claims", [
    {"sub": ""}, {"iss": "other"}, {"aud": "another-app"},
    {"email_verified": False}, {"email": None}, {"email": "missing-domain@"},
    {"email": "member@example.com", "email_verified": False},
])
def test_invalid_claims(google, claims):
    google.return_value.update(claims)
    assert TestClient(app).post(LOGIN, json=TOKEN).status_code == 400
    assert google.call_args.kwargs["audience"] == CLIENT_ID
    db_helper.db.users.find_one.assert_not_called()


def test_google_unavailable(google):
    google.side_effect = TransportError("connection error")
    assert TestClient(app).post(LOGIN, json=TOKEN).status_code == 503


@pytest_asyncio.fixture
async def mongo_api(monkeypatch):
    client = AsyncIOMotorClient("mongodb://127.0.0.1:27017", serverSelectionTimeoutMS=1500)
    name = "todolist_test_" + uuid4().hex
    try:
        await client.admin.command("ping")
    except ServerSelectionTimeoutError:
        client.close()
        pytest.skip("Local MongoDB unavailable")
    db = client[name]
    monkeypatch.setattr(db_helper, "db", db)
    try:
        await init_indexes()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            yield db, api
    finally:
        await client.drop_database(name)
        client.close()


@pytest.mark.asyncio
async def test_register_and_return_with_google(mongo_api, google):
    db, api = mongo_api
    results = await asyncio.gather(*(api.post(LOGIN, json=TOKEN) for _ in range(2)))
    assert all(result.status_code == 200 for result in results)
    user = await db.users.find_one({"email": EMAIL})
    assert user["hashed_password"] is None and user["google_sub"] == "google-user-1"
    google.return_value["email"] = "changed@gmail.com"
    login = await api.post(LOGIN, json=TOKEN)
    assert await db.users.count_documents({}) == 1
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    me = (await api.get("/api/auth/me", headers=headers)).json()
    assert me["id"] == str(user["_id"]) and "google_sub" not in me
    google.return_value.update(sub="different-user", email=EMAIL)
    assert (await api.post(LOGIN, json=TOKEN)).status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize("claims", [
    {"email": "Member@Example.com"},
    {"email": "Teacher@school.edu.vn", "hd": "school.edu.vn"},
])
async def test_google_sign_in_other_domains(mongo_api, google, claims):
    db, api = mongo_api
    google.return_value.update(claims)
    for _ in range(2):
        login = await api.post(LOGIN, json=TOKEN)
        assert login.status_code == 200
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        me = (await api.get("/api/auth/me", headers=headers)).json()
        assert me["email"] == claims["email"].lower()
    assert await db.users.count_documents({}) == 1
    google.return_value["sub"] = "another-account"
    assert (await api.post(LOGIN, json=TOKEN)).status_code == 409


@pytest.mark.asyncio
async def test_reject_link_to_unbound_non_gmail_account(mongo_api, google):
    db, api = mongo_api
    google.return_value["email"] = "member@example.com"
    await db.users.insert_one({"email": "member@example.com", "hashed_password": None})
    assert (await api.post(LOGIN, json=TOKEN)).status_code == 409
    assert not await db.users.find_one({"google_sub": "google-user-1"})


@pytest.mark.asyncio
async def test_password_registration_other_domain(mongo_api):
    _, api = mongo_api
    account = {"email": "Member@Example.com", "password": "test-password"}
    response = await api.post("/api/auth/register", json=account)
    assert response.status_code == 200 and response.json()["email"] == "member@example.com"
    account["email"] = "MEMBER@example.com"
    assert (await api.post("/api/auth/login", json=account)).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("email", [EMAIL, "member@example.com"])
async def test_link_existing_account_once(mongo_api, google, email):
    db, api = mongo_api
    google.return_value["email"] = email
    password = "test-password"
    hashed = get_password_hash(password)
    result = await db.users.insert_one({"email": email, "hashed_password": hashed, "created_at": utc_now()})
    challenge = await api.post(LOGIN, json=TOKEN)
    assert challenge.status_code == 409
    assert challenge.json()["detail"] == {"code": "password_required", "email": email}
    assert (await api.post(LOGIN, json={**TOKEN, "password": "wrong"})).status_code == 401
    assert not await db.users.find_one({"google_sub": "google-user-1"})
    assert (await api.post(LOGIN, json={**TOKEN, "password": password})).status_code == 200
    assert (await api.post(LOGIN, json=TOKEN)).status_code == 200
    record = await db.users.find_one({"google_sub": "google-user-1"})
    assert record["_id"] == result.inserted_id and record["hashed_password"] == hashed


@pytest.mark.asyncio
async def test_legacy_google_account(mongo_api):
    db, api = mongo_api
    result = await db.users.insert_one({"email": EMAIL, "hashed_password": None, "created_at": utc_now()})
    assert (await api.post(LOGIN, json=TOKEN)).status_code == 200
    assert (await db.users.find_one({"google_sub": "google-user-1"}))["_id"] == result.inserted_id
