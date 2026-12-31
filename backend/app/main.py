import logging
from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from bson import ObjectId

from slowapi.errors import RateLimitExceeded
from pymongo.errors import DuplicateKeyError

from .config import settings
from .limiter import limiter
from .database import connect_to_mongo, close_mongo_connection, get_db
from .utils import utc_now
from .models import (
    UserRegister, UserLogin, UserResponse, Token, serialize_doc, LEGACY_GOOGLE_PLACEHOLDER
)
from .auth import get_password_hash, verify_password, create_access_token, get_current_user
from .scheduler import start_scheduler, shutdown_scheduler
from .routers.google import router as google_router
from .routers.todos import router as todos_router
from .routers.chat import router as chat_router
from .routers.projects import router as projects_router

# Logging Configuration with Credential Redaction
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("todolist_api")

app = FastAPI(title="To Do List AI Assistant", version="1.0.0")
app.state.limiter = limiter

app.include_router(google_router)
app.include_router(todos_router)
app.include_router(chat_router)
app.include_router(projects_router)


@app.exception_handler(RateLimitExceeded)
async def custom_rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút."}
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers if hasattr(exc, "headers") else None
        )
    logger.error(f"[Unhandled Error] Path: {request.url.path} | Error: {exc.__class__.__name__}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Đã xảy ra lỗi máy chủ nội bộ. Vui lòng thử lại sau."}
    )

# Setup Strict CORS without regex wildcards
cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Startup and Shutdown Lifecycle Hooks
@app.on_event("startup")
async def startup_db_client():
    await connect_to_mongo()
    start_scheduler()

@app.on_event("shutdown")
async def shutdown_db_client():
    await close_mongo_connection()
    shutdown_scheduler()

@app.get("/")
def read_root():
    return {"message": "Welcome to To Do List AI API"}

# ==========================================
# AUTH ENDPOINTS
# ==========================================

@app.post("/api/auth/register", response_model=UserResponse)
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def register_user(request: Request, user_in: UserRegister, db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu chưa sẵn sàng")
        
    # Check if user already exists
    existing_user = await db.users.find_one({"email": user_in.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Địa chỉ email này đã được đăng ký trước đó."
        )
        
    hashed_password = get_password_hash(user_in.password)
    new_user = {
        "email": user_in.email,
        "hashed_password": hashed_password,
        "created_at": utc_now()
    }
    
    try:
        result = await db.users.insert_one(new_user)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Địa chỉ email này đã được đăng ký trước đó."
        )
    created_user = await db.users.find_one({"_id": result.inserted_id})
    return serialize_doc(created_user)

@app.post("/api/auth/login", response_model=Token)
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def login_user(request: Request, user_in: UserLogin, db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu chưa sẵn sàng")
        
    # Check user email
    user = await db.users.find_one({"email": user_in.email})
    if (not user or not user.get("hashed_password")
            or user_in.password == LEGACY_GOOGLE_PLACEHOLDER
            or not verify_password(user_in.password, user["hashed_password"])):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không chính xác."
        )
        
    access_token = create_access_token(data={"sub": user["email"]})
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/api/auth/me", response_model=UserResponse)
async def get_me(current_user = Depends(get_current_user), db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu chưa sẵn sàng")
    return {
        **current_user,
        "has_hf_token": bool(current_user.get("hf_token")),
        "groq_model": settings.GROQ_MODEL if settings.groq_enabled else None,
    }


# Existing users can remove a previously saved token. It is never used for chat.
@app.delete("/api/users/hf-token")
async def delete_hf_token(current_user = Depends(get_current_user), db = Depends(get_db)):
    if db is None:
        raise HTTPException(status_code=503, detail="Cơ sở dữ liệu chưa sẵn sàng")
    
    await db.users.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$unset": {"hf_token": ""}}
    )
    return {"message": "Đã xóa Hugging Face Token"}
