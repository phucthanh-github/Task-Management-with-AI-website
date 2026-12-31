from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe

from bson import ObjectId
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from pymongo import ReturnDocument

from .. import mail
from ..models import ProjectCreate, MemberCreate, serialize_doc
from ..utils import make_utc, utc_now


def project_view(doc, user_id):
    view = serialize_doc(doc)
    invitations = view.pop("invitations", [])
    manager = doc["manager_id"] == user_id
    view["role"] = "manager" if manager else "member"
    if manager:
        now = utc_now()
        view["pending_emails"] = [i["email"] for i in invitations if make_utc(i["expires_at"]) > now]
    return view


async def list_projects(db, user_id: str):
    cursor = db.projects.find({"members.id": user_id}).sort("created_at", -1)
    return [project_view(doc, user_id) async for doc in cursor]


async def require_project(db, user_id: str, project_id: str, *, manager=False):
    if not isinstance(project_id, str) or not ObjectId.is_valid(project_id):
        raise HTTPException(400, "Mã dự án không hợp lệ.")
    doc = await db.projects.find_one({"_id": ObjectId(project_id), "members.id": user_id})
    if not doc:
        raise HTTPException(404, "Không tìm thấy dự án của bạn.")
    if manager and doc["manager_id"] != user_id:
        raise HTTPException(403, "Chỉ quản lý dự án mới có quyền thực hiện thao tác này.")
    return project_view(doc, user_id)


async def create_project(db, user_id: str, payload: ProjectCreate):
    user = await db.users.find_one({"_id": ObjectId(user_id)}, {"email": 1})
    if not user:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    doc = {
        "name": payload.name,
        "manager_id": user_id,
        "members": [{"id": user_id, "email": user["email"]}],
        "created_at": utc_now(),
    }
    result = await db.projects.insert_one(doc)
    return project_view({**doc, "_id": result.inserted_id}, user_id)


async def invite_member(db, user_id: str, project_id: str, payload: MemberCreate):
    project = await require_project(db, user_id, project_id, manager=True)
    email = payload.email
    if any(m["email"] == email for m in project["members"]):
        raise HTTPException(409, "Tài khoản này đã tham gia dự án.")
    if not mail.smtp_configured():
        raise HTTPException(503, "Máy chủ chưa cấu hình gửi email. Chưa gửi lời mời.")

    manager = next(m["email"] for m in project["members"] if m["id"] == user_id)
    token = token_urlsafe(32)
    now = utc_now()
    invitation = {
        "email": email, "digest": sha256(token.encode()).hexdigest(),
        "expires_at": now + timedelta(days=7),
    }
    scope = {"_id": ObjectId(project_id), "manager_id": user_id}
    await db.projects.update_one(scope, {"$pull": {"invitations": {"expires_at": {"$lte": now}}}})
    # Reserve the address before SMTP so concurrent requests cannot send two invitations.
    doc = await db.projects.find_one_and_update(
        {**scope, "members.email": {"$ne": email}, "invitations.email": {"$ne": email}},
        {"$push": {"invitations": invitation}},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        raise HTTPException(409, "Địa chỉ này đã được mời hoặc đã tham gia dự án.")
    sent = await run_in_threadpool(mail.send_invitation_email, email, project["name"], manager, token)
    if not sent:
        await db.projects.update_one(scope, {"$pull": {"invitations": {"digest": invitation["digest"]}}})
        raise HTTPException(502, "Không gửi được thư mời. Hãy kiểm tra cấu hình email và thử lại.")
    return project_view(doc, user_id)


async def cancel_invitation(db, user_id: str, project_id: str, payload: MemberCreate):
    await require_project(db, user_id, project_id, manager=True)
    doc = await db.projects.find_one_and_update(
        {"_id": ObjectId(project_id), "manager_id": user_id, "invitations.email": payload.email},
        {"$pull": {"invitations": {"email": payload.email}}},
        return_document=ReturnDocument.AFTER,
    )
    if not doc:
        raise HTTPException(404, "Lời mời không còn hiệu lực.")
    return project_view(doc, user_id)


async def respond_to_invitation(db, user, token: str, *, accept: bool):
    digest = sha256(token.encode()).hexdigest()
    query = {"invitations": {"$elemMatch": {
        "digest": digest, "email": user["email"], "expires_at": {"$gt": utc_now()},
    }}, "members.id": {"$ne": user["id"]}}
    if accept:
        # Consume the token and grant access in the same atomic write.
        doc = await db.projects.find_one_and_update(
            query,
            {"$pull": {"invitations": {"digest": digest}},
             "$push": {"members": {"id": user["id"], "email": user["email"]}}},
            return_document=ReturnDocument.AFTER,
        )
    else:
        doc = await db.projects.find_one(query, {"name": 1})
    if not doc:
        raise HTTPException(404, "Lời mời đã hết hạn, đã được xử lý hoặc không dành cho tài khoản này.")
    return project_view(doc, user["id"]) if accept else {"name": doc["name"]}


def check_assignee(project, user_id: str, assignee_id: str):
    if user_id != assignee_id and project["role"] != "manager":
        raise HTTPException(403, "Chỉ quản lý dự án mới có thể giao việc cho người khác.")
    if not any(m["id"] == assignee_id for m in project["members"]):
        raise HTTPException(400, "Người thực hiện phải là thành viên của dự án.")
