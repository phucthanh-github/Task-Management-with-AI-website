from pydantic import AfterValidator, BaseModel, Field, EmailStr, field_validator, ConfigDict
from typing import Annotated, Optional, List, Literal
from datetime import datetime
from .utils import utc_now

# Helper to serialize MongoDB object IDs
def serialize_doc(doc) -> dict:
    if not doc:
        return {}
    doc = dict(doc)
    if "_id" in doc:
        doc["id"] = str(doc["_id"])
        del doc["_id"]
    return doc

def serialize_list(docs) -> list:
    return [serialize_doc(doc) for doc in docs]

# Legacy Google-only accounts used a shared placeholder instead of a password.
# Reject it at both password entry points without rewriting existing users.
LEGACY_GOOGLE_PLACEHOLDER = "google_signed_in_oauth_account"


# Auth Schemas
AccountEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class UserRegister(BaseModel):
    email: AccountEmail
    password: str = Field(..., min_length=8, max_length=128, description="Mật khẩu từ 8 đến 128 ký tự")

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Mật khẩu không được chứa toàn khoảng trắng")
        if v == LEGACY_GOOGLE_PLACEHOLDER:
            raise ValueError("Vui lòng chọn mật khẩu khác.")
        return v

class UserLogin(BaseModel):
    email: AccountEmail
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Mật khẩu không được chứa toàn khoảng trắng")
        return v

class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime
    has_hf_token: bool = False
    groq_model: str | None = None

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class ProjectCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=100)


class MemberCreate(BaseModel):
    email: AccountEmail


class InvitationToken(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class MemberResponse(BaseModel):
    id: str
    email: str


class ProjectResponse(BaseModel):
    id: str
    name: str
    manager_id: str
    role: Literal["manager", "member"]
    members: List[MemberResponse]
    pending_emails: list[EmailStr] = Field(default_factory=list)
    created_at: datetime


# Todo Schemas
class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: Optional[str] = None
    assignee_id: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=200, description="Tiêu đề công việc")
    description: Optional[str] = Field(default="", max_length=2000, description="Mô tả chi tiết công việc")
    deadline: Optional[datetime] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Tiêu đề công việc không được chỉ chứa khoảng trắng")
        return s

class TodoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assignee_id: Optional[str] = None
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[str] = None  # pending, in_progress, completed
    deadline: Optional[datetime] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            s = v.strip()
            if not s:
                raise ValueError("Tiêu đề công việc không được chỉ chứa khoảng trắng")
            return s
        return v

class TodoResponse(BaseModel):
    id: str
    user_id: str
    project_id: Optional[str] = None
    created_by: Optional[str] = None
    title: str
    description: str
    status: str  # pending, in_progress, completed, overdue
    deadline: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    reminded: bool

class PaginatedTodoResponse(BaseModel):
    items: List[TodoResponse]
    next_cursor: Optional[str] = None

# Chat Schemas
class ChatMessagePayload(BaseModel):
    project_id: Optional[str] = None
    team: bool = False
    message: str = Field(..., min_length=1, max_length=2000, description="Nội dung tin nhắn chat")

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Nội dung chat không được chứa toàn khoảng trắng")
        return s

class ChatMessageModel(BaseModel):
    sender: str  # "user" or "assistant"
    ask_email: bool = False
    content: str
    timestamp: datetime = Field(default_factory=utc_now)

class ChatHistoryResponse(BaseModel):
    messages: List[ChatMessageModel]

class PaginatedChatHistoryResponse(BaseModel):
    items: List[ChatMessageModel]
    next_cursor: Optional[str] = None


