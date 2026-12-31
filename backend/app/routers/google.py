from functools import partial

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, TypeAdapter
from pymongo.errors import DuplicateKeyError

from ..auth import create_access_token, verify_password
from ..config import settings
from ..database import get_db
from ..limiter import limiter
from ..models import AccountEmail, LEGACY_GOOGLE_PLACEHOLDER, Token
from ..utils import utc_now

router = APIRouter(prefix="/api/auth", tags=["Google Sign-In"])
account_email = TypeAdapter(AccountEmail)


class GoogleTokenPayload(BaseModel):
    token: str
    password: str | None = None


@router.get("/google-config")
async def google_config():
    return {"client_id": settings.google_client_id}


def verify_google_token(token: str, client_id: str) -> tuple[str, str]:
    try:
        claims = id_token.verify_oauth2_token(
            token, partial(google_requests.Request(), timeout=8), audience=client_id
        )
        subject = claims.get("sub")
        email = account_email.validate_python(claims.get("email"))
        if (claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
                or claims.get("aud") != client_id
                or claims.get("email_verified") is not True
                or not isinstance(subject, str) or not subject.strip()):
            raise ValueError()
    except TransportError:
        raise HTTPException(503, "Không thể kết nối tới Google. Vui lòng thử lại sau.") from None
    except (GoogleAuthError, ValueError, TypeError, KeyError):
        raise HTTPException(400, "Mã xác thực Google ID Token không hợp lệ hoặc đã hết hạn.") from None

    return subject, email


async def google_account(users, subject: str, email: str, password: str | None) -> str:
    # Keep the local email (and existing JWT subject) even if Google's address changes.
    linked = await users.find_one({"google_sub": subject})
    if linked:
        return linked["email"]

    existing = await users.find_one({"email": email})
    conflict = HTTPException(409, "Không thể liên kết với tài khoản Google này.")
    try:
        if not existing:
            await users.insert_one({
                "email": email, "google_sub": subject, "hashed_password": None, "created_at": utc_now()
            })
            return email

        if existing.get("google_sub") == subject:
            return email
        if existing.get("google_sub") is not None:
            raise conflict

        # Only Gmail accounts could have been created by the legacy Google flow.
        # Never merge another provider's account on an email match alone.
        hashed = existing.get("hashed_password")
        legacy = not hashed or await run_in_threadpool(verify_password, LEGACY_GOOGLE_PLACEHOLDER, hashed)
        if legacy:
            if not email.endswith("@gmail.com"):
                raise conflict
        else:
            if password is None:
                raise HTTPException(409, {"code": "password_required", "email": email})
            if not await run_in_threadpool(verify_password, password, hashed):
                raise HTTPException(401, "Mật khẩu tài khoản Todo List AI không chính xác.")

        result = await users.update_one(
            {"_id": existing["_id"], "google_sub": None, "hashed_password": hashed},
            {"$set": {"google_sub": subject}},
        )
        if result.matched_count:
            return email
    except DuplicateKeyError:
        # Another request may have registered this identity concurrently.
        pass
    if await users.find_one({"google_sub": subject, "email": email}):
        return email
    raise conflict


@router.post("/google-login", response_model=Token)
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def google_login(request: Request, payload: GoogleTokenPayload, db=Depends(get_db)):
    if db is None:
        raise HTTPException(503, "Cơ sở dữ liệu chưa sẵn sàng")
    client_id = settings.google_client_id
    if not client_id:
        raise HTTPException(503, "Máy chủ chưa cấu hình đăng nhập bằng Google.")
    token = payload.token.strip()
    if not token or len(token) > 16384:
        raise HTTPException(400, "Mã xác thực Google ID Token không hợp lệ.")
    subject, email = await run_in_threadpool(verify_google_token, token, client_id)
    account = await google_account(db.users, subject, email, payload.password)
    return {"access_token": create_access_token({"sub": account}), "token_type": "bearer"}
