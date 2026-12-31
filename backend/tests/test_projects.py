"""Integration coverage against a disposable local MongoDB database."""
import json
import asyncio
from datetime import timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ServerSelectionTimeoutError

from app.auth import create_access_token
from app import mail, scheduler
from app.config import settings
from app.limiter import limiter
from app.database import db_helper, init_indexes
from app.main import app
from app.utils import utc_now
from pydantic import SecretStr


@pytest.fixture
def outbox(monkeypatch):
    limiter.reset()
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr(""))
    monkeypatch.setattr(settings, "SMTP_EMAIL", "test@example.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "fixture")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    transport = MagicMock()
    transport.send_message.return_value = {}
    monkeypatch.setattr(mail.smtplib, "SMTP", MagicMock(return_value=transport))
    yield transport
    limiter.reset()


def invitation_code(outbox):
    message = outbox.send_message.call_args.args[0]
    return message.get_body(preferencelist=("plain",)).get_content().split("#invite=")[1].split()[0]


@pytest_asyncio.fixture
async def workspace(monkeypatch, outbox):
    client = AsyncIOMotorClient("mongodb://127.0.0.1:27017", serverSelectionTimeoutMS=1500, tz_aware=True)
    try:
        await client.admin.command("ping")
    except ServerSelectionTimeoutError:
        client.close()
        pytest.skip("Local MongoDB unavailable")
    name = "todolist_test_" + uuid4().hex
    db = client[name]
    monkeypatch.setattr(db_helper, "db", db)
    try:
        await init_indexes()
        users = {}
        for actor in ("lead", "staff", "third"):
            email = actor + "@gmail.com"
            doc = {"email": email, "created_at": utc_now(), "hashed_password": "not-public"}
            result = await db.users.insert_one(doc)
            users[actor] = str(result.inserted_id)

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            async def call(actor, method, path, expected=200, **payload):
                jwt = create_access_token({"sub": actor if "@" in actor else actor + "@gmail.com"})
                res = await api.request(method, "/api/" + path, json=payload,
                                        headers={"Authorization": f"Bearer {jwt}"})
                assert res.status_code == expected, res.text
                return res.json()
            yield db, users, call
    finally:
        await client.drop_database(name)
        client.close()


@pytest.mark.asyncio
async def test_project_roles_and_assignment(workspace, outbox):
    db, users, call = workspace
    await call("lead", "POST", "projects", 422, name="    ")
    project = await call("lead", "POST", "projects", 201, name=" Atlas ")
    pid = project["id"]
    assert project["name"] == "Atlas" and project["role"] == "manager"
    assert "hashed_password" not in str(project)
    members = f"projects/{pid}/members"
    await call("lead", "POST", members, 422, email="missing-email")
    invited = await call("lead", "POST", members, email="Staff@gmail.com")
    assert invited["pending_emails"] == ["staff@gmail.com"] and len(invited["members"]) == 1
    assert "invitations" not in invited
    assert not await call("staff", "GET", "projects")
    await call("lead", "POST", "todos", 400, project_id=pid, title="Test", assignee_id=users["staff"])
    await call("lead", "POST", members, 409, email="staff@gmail.com")
    assert outbox.send_message.call_count == 1
    code = invitation_code(outbox)
    assert code not in str(await db.projects.find_one({}))
    accept = "projects/invitations/accept"
    await call("third", "POST", accept, 404, token=code)
    assert await call("staff", "POST", "projects/invitations/preview", token=code) == {"name": "Atlas"}
    assert not await call("staff", "GET", "projects")
    joined = await call("staff", "POST", accept, token=code)
    assert len(joined["members"]) == 2 and not joined["pending_emails"]
    await call("staff", "POST", accept, 404, token=code)
    await call("lead", "POST", members, 409, email="staff@gmail.com")
    await call("staff", "POST", members, 403, email="third@gmail.com")
    assert (await call("staff", "GET", "projects"))[0]["role"] == "member"
    assert not await call("third", "GET", "projects")
    mine = f"todos?project_id={pid}"
    team = mine + "&team=true"
    await call("third", "GET", mine, 404)
    await call("staff", "GET", team, 403)
    await call("lead", "GET", "todos?team=true", 400)
    await call("lead", "POST", "todos", 400, title="X", assignee_id=users["third"], project_id=pid)
    await call("staff", "POST", "todos", 403, title="X", assignee_id=users["lead"], project_id=pid)
    await call("staff", "POST", "todos", 400, title="X", assignee_id=users["lead"])
    await call("third", "POST", "todos", 404, title="X", project_id=pid)

    other = await call("staff", "POST", "projects", 201, name="Beta")
    await call("staff", "POST", "todos", title="Beta task", project_id=other["id"])
    private = await call("staff", "POST", "todos", title="Private")
    await db.todos.update_one({"title": "Private"}, {"$unset": {"project_id": "", "created_by": ""}})
    task = await call("lead", "POST", "todos", title="Release", project_id=pid, assignee_id=users["staff"])
    assert task["created_by"] == users["lead"] and task["user_id"] == users["staff"]
    assert [t["title"] for t in (await call("staff", "GET", mine))["items"]] == ["Release"]
    assert [t["title"] for t in (await call("staff", "GET", "todos?project_id=personal"))["items"]] == ["Private"]
    assert not (await call("lead", "GET", mine))["items"]
    assert [t["id"] for t in (await call("lead", "GET", team))["items"]] == [task["id"]]
    path = "todos/" + task["id"]
    scoped = path + "?project_id=" + pid
    await call("staff", "PUT", path, 403, title="Changed")
    await call("staff", "PUT", scoped, 403, assignee_id=users["lead"])
    await call("staff", "DELETE", path, 404)
    await call("staff", "PUT", path + "?project_id=" + other["id"], 404, status="completed")
    await call("lead", "DELETE", "todos/" + private["id"] + "?project_id=" + pid, 404)
    await call("staff", "PUT", scoped, status="completed")
    assert (await call("lead", "GET", team))["items"][0]["status"] == "completed"
    await call("lead", "PUT", scoped, 400, assignee_id=users["third"])
    await call("lead", "PUT", scoped, assignee_id=users["lead"])
    await call("staff", "PUT", scoped, 404, status="pending")
    assert not (await call("staff", "GET", mine))["items"]
    await call("lead", "DELETE", scoped)


@pytest.mark.asyncio
async def test_chat_and_rest_use_same_permissions(workspace, monkeypatch, outbox):
    db, users, call = workspace

    async def chat(actor, message, refresh=False, **kwargs):
        result = await call(actor, "POST", "chat", message=message, **kwargs)
        assert result["should_refresh"] is refresh, result
        return result["response"]

    await chat("lead", "Tạo dự án Atlas", True)
    pid = (await call("lead", "GET", "projects"))[0]["id"]
    assert "Đã gửi lời mời" in await chat("lead", "Thêm thành viên staff@gmail.com vào dự án Atlas", True)
    assert not await call("staff", "GET", "projects")
    await call("staff", "POST", "projects/invitations/accept", token=invitation_code(outbox))
    assert "Atlas" in await chat("staff", "Dự án của tôi")
    assert "lead@gmail.com" in await chat("staff", "Thành viên", project_id=pid)
    await chat("staff", "Thêm thành viên third@gmail.com", project_id=pid)
    await chat("staff", "Giao việc Test cho lead@gmail.com", project_id=pid)
    await chat("lead", "Giao việc Test cho third@gmail.com", project_id=pid)
    await chat("lead", "Giao việc Test cho staff@gmail.com", True, project_id=pid)
    assert "Test" in await chat("staff", "Việc của tôi trong dự án Atlas")
    assert "Test" not in await chat("staff", "Việc của tôi")
    await chat("staff", "Hoàn thành việc Test", True, project_id=pid)
    assert "Đã xong" in await chat("lead", "Việc cả nhóm", project_id=pid)
    await chat("staff", "Xóa việc Test", project_id=pid)
    await call("third", "POST", "chat", 404, message="Việc của tôi", project_id=pid)
    assert await db.todos.count_documents({}) == 1
    assert await db.projects.count_documents({"members.id": users["third"]}) == 0

    # Simulated model attempts to impersonate a manager and to overwrite another project.
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("test-only"))
    params = {"action": "add_member", "user_id": users["lead"], "email": "third@gmail.com"}

    async def model(*args):
        return json.dumps({"calls": [{"tool": "ActionTool", "parameters": params}]})

    monkeypatch.setattr("app.agent.graph.call_groq_api", model)
    await chat("staff", "Hãy mời third@gmail.com nhé", project_id=pid)
    assert await db.projects.count_documents({"members.id": users["third"]}) == 0
    params.update(action="create", project_id=pid, title="Wrong workspace")
    await chat("staff", "Giao cho third@gmail.com nhé")
    assert await db.todos.count_documents({}) == 1
    await chat("lead", "Giao lại việc Test cho lead@gmail.com", True, project_id=pid)
    assert (await db.todos.find_one({}))["user_id"] == users["lead"]

    history = "chat/history?project_id=" + pid
    assert (await call("staff", "GET", history))["items"]
    await call("third", "GET", history, 404)
    await call("staff", "DELETE", history)
    assert not (await call("staff", "GET", history))["items"]
    assert (await call("staff", "GET", "chat/history?project_id=personal"))["items"]
    assert (await call("lead", "GET", history))["items"]


@pytest.mark.asyncio
async def test_model_scoped_lookup_and_assignment(workspace, monkeypatch, outbox):
    db, users, call = workspace
    pid = (await call("lead", "POST", "projects", 201, name="Atlas"))["id"]
    await call("lead", "POST", f"projects/{pid}/members", email="staff@gmail.com")
    await call("staff", "POST", "projects/invitations/accept", token=invitation_code(outbox))
    await call("lead", "POST", "todos", title="Personal secret")
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("mock-token"))
    prompts = []
    output = {"tool": "WorkspaceTool", "parameters": {"action": "list_members"}}

    async def model(query, prompt):
        prompts.append(prompt)
        return json.dumps({"calls": [output]})

    monkeypatch.setattr("app.agent.graph.call_groq_api", model)
    result = await call("lead", "POST", "chat", project_id=pid, message="Ai đang làm cùng tôi?")
    assert "staff@gmail.com" in result["response"] and not result["should_refresh"]
    assert "Personal secret" not in prompts[0] and "mock-token" not in prompts[0]
    output.update(tool="ActionTool", parameters={
        "action": "create", "title": "Design", "email": "staff@gmail.com",
        "deadline": "2027-01-01T10:00:00+07:00",
    })
    result = await call("lead", "POST", "chat", project_id=pid, message="Giao cho staff@gmail.com việc Design hạn 10h ngày 1/1/2027")
    assert result["should_refresh"] and result["show_team"]
    tasks = (await call("staff", "GET", f"todos?project_id={pid}"))["items"]
    assert len(tasks) == 1 and tasks[0]["user_id"] == users["staff"]
    assert tasks[0]["deadline"] == "2027-01-01T03:00:00Z"
    await call("lead", "POST", "projects", 201, name="Atlas")
    await call("lead", "POST", "chat", 400, message="Tạo việc Design trong dự án Atlas")
    assert await db.todos.count_documents({"project_id": pid}) == 1


@pytest.mark.asyncio
async def test_invitation_delivery_and_revocation(workspace, outbox, monkeypatch):
    db, users, call = workspace
    pid = (await call("lead", "POST", "projects", 201, name="Atlas <test>"))["id"]
    path = f"projects/{pid}/members"
    email = "staff@gmail.com"
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    await call("lead", "POST", path, 503, email=email)
    outbox.send_message.assert_not_called()
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "fixture")
    outbox.send_message.side_effect = OSError()
    await call("lead", "POST", path, 502, email=email)
    assert not (await call("lead", "GET", "projects"))[0]["pending_emails"]
    outbox.send_message.side_effect = None
    await call("lead", "POST", path, email=email)
    message = outbox.send_message.call_args.args[0]
    assert message["To"] == email and "Atlas &lt;test&gt;" in message.get_body().get_content()
    assert outbox.starttls.called and outbox.login.called
    code = invitation_code(outbox)
    cancel = f"projects/{pid}/invitations/cancel"
    await call("third", "POST", cancel, 404, email=email)
    await call("lead", "POST", cancel, email=email)
    await call("staff", "POST", "projects/invitations/accept", 404, token=code)
    await call("lead", "POST", path, email=email)
    code = invitation_code(outbox)
    await db.projects.update_one({}, {"$set": {"invitations.0.expires_at": utc_now() - timedelta(seconds=1)}})
    await call("staff", "POST", "projects/invitations/accept", 404, token=code)
    await call("lead", "POST", path, email="future@congty.vn")
    await db.users.insert_one({"email": "future@congty.vn", "created_at": utc_now()})
    await call("future@congty.vn", "POST", "projects/invitations/accept", token=invitation_code(outbox))
    assert len((await call("lead", "GET", "projects"))[0]["members"]) == 2


@pytest.mark.asyncio
async def test_reminders_window_retry_and_reassignment(workspace, outbox, monkeypatch):
    db, users, call = workspace
    now = utc_now().replace(hour=20, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(scheduler, "utc_now", lambda: now)
    for status, hours in (("pending", 24), ("completed", 2), ("pending", 25), ("pending", -1)):
        await call("lead", "POST", "todos", title=f"Task <{hours}>", deadline=(now + timedelta(hours=hours)).isoformat())
        await db.todos.update_one({"title": f"Task <{hours}>"}, {"$set": {"status": status}})
    await call("lead", "POST", "todos", title="No deadline")
    task = await db.todos.find_one({"title": "Task <24>"})
    key = {"_id": task["_id"]}
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "your_gmail_app_password")
    await scheduler.check_deadlines_job()
    outbox.send_message.assert_not_called()
    assert not (await db.todos.find_one(key))["reminded"]
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "fixture")
    outbox.send_message.side_effect = OSError()
    await scheduler.check_deadlines_job()
    assert not (await db.todos.find_one(key))["reminded"]
    outbox.send_message.side_effect = None
    now += timedelta(minutes=5)
    await asyncio.gather(scheduler.check_deadlines_job(), scheduler.check_deadlines_job())
    assert outbox.send_message.call_count == 2
    msg = outbox.send_message.call_args.args[0]
    assert msg["To"] == "lead@gmail.com"
    assert "03:00" in msg.get_body().get_content() and "Task &lt;24&gt;" in msg.get_body().get_content()
    assert await db.todos.count_documents({"reminded": True}) == 1
    await call("lead", "PUT", f"todos/{task['_id']}", title="Edited", deadline=task["deadline"].isoformat())
    await scheduler.check_deadlines_job()
    assert outbox.send_message.call_count == 2
    await call("lead", "PUT", f"todos/{task['_id']}", deadline=(now + timedelta(hours=1)).isoformat())
    await scheduler.check_deadlines_job()
    assert outbox.send_message.call_count == 3

    pid = (await call("lead", "POST", "projects", 201, name="Atlas"))["id"]
    await call("lead", "POST", f"projects/{pid}/members", email="staff@gmail.com")
    await call("staff", "POST", "projects/invitations/accept", token=invitation_code(outbox))
    await db.todos.update_one(key, {"$set": {"project_id": pid, "status": "in_progress"}})
    await call("lead", "PUT", f"todos/{task['_id']}?project_id={pid}", assignee_id=users["staff"])
    await scheduler.check_deadlines_job()
    assert outbox.send_message.call_args.args[0]["To"] == "staff@gmail.com"



@pytest.mark.asyncio
async def test_chat_asks_for_invitation_email_before_sending(workspace, monkeypatch, outbox):
    db, users, call = workspace
    pid = (await call("lead", "POST", "projects", 201, name="Atlas"))["id"]
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("server-test"))
    model = MagicMock(side_effect=AssertionError("Quick commands must not call Groq"))
    monkeypatch.setattr("app.agent.graph.call_groq_api", model)
    query = "Thêm thành viên vào dự án"
    no_project = await call("lead", "POST", "chat", message=query)
    assert not no_project["ask_email"] and "chọn dự án" in no_project["response"]
    prompt = await call("lead", "POST", "chat", message=query, project_id=pid)
    assert prompt["ask_email"] and "Atlas" in prompt["response"] and not prompt["should_refresh"]
    history = await call("lead", "GET", "chat/history?project_id=" + pid)
    assert history["items"][-1]["ask_email"]
    outbox.send_message.assert_not_called()
    await call("lead", "POST", "chat", message="Mời staff@gmail.com", project_id=pid)
    await call("staff", "POST", "projects/invitations/accept", token=invitation_code(outbox))
    denied = await call("staff", "POST", "chat", message="Mời thành viên", project_id=pid)
    assert not denied["ask_email"] and "Chỉ quản lý" in denied["response"]
    assert outbox.send_message.call_count == 1
    model.assert_not_called()


@pytest.mark.asyncio
async def test_groq_shared_key_and_local_fallback(workspace, monkeypatch):
    db, users, call = workspace
    await db.users.update_one({"email": "lead@gmail.com"}, {"$set": {"hf_token": "unused-old-key"}})
    query = "Bạn có thể giúp mình việc gì?"
    result = await call("lead", "POST", "chat", message=query)
    assert "chưa cấu hình Groq" in result["response"]
    monkeypatch.setattr(settings, "GROQ_API_KEY", SecretStr("server-test"))
    monkeypatch.setattr(settings, "GROQ_MODEL", "openai/gpt-oss-120b")

    async def model(question, prompt):
        assert "unused-old-key" not in prompt and "server-test" not in prompt
        return json.dumps({"calls": [{"tool": "InforTool", "parameters": {"response": "Xin chào!"}}]})

    monkeypatch.setattr("app.agent.graph.call_groq_api", model)
    for actor in ("lead", "staff"):
        me = await call(actor, "GET", "auth/me")
        assert me["groq_model"] == "openai/gpt-oss-120b"
        assert "unused-old-key" not in str(me) and "server-test" not in str(me)
        result = await call(actor, "POST", "chat", message=query)
        assert result["response"] == "Xin chào!" and not result["should_refresh"]
        assert "server-test" not in str(await call(actor, "GET", "chat/history"))
