"""
schemas.py
----------
Pydantic schemas for request/response validation.
"""

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator

COMPLAINT_MIN_CHARS = 10
COMPLAINT_MAX_CHARS = 5000
FOLLOWUP_MAX_CHARS = 2000


def _stripped(value: str, minimum: int, label: str) -> str:
    value = value.strip()
    if len(value) < minimum:
        raise ValueError(f"{label} must be at least {minimum} characters")
    return value


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(..., max_length=100)
    password: str = Field(..., min_length=6)

    @field_validator("username")
    @classmethod
    def _username(cls, value: str) -> str:
        return _stripped(value, 2, "Name")

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        # bcrypt only reads the first 72 bytes; reject rather than silently truncate.
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 bytes long")
        return value


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str
    email: str
    is_admin: bool


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    is_admin: bool
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None

    class Config:
        from_attributes = True


class SessionOut(BaseModel):
    user: Optional[UserOut] = None


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    sources_json: Optional[str] = None
    created_at: datetime
    # Filled in for assistant messages: "ok", "weak" or "none".
    context_quality: Optional[str] = None
    unverified_references: List[str] = []

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

class ConversationCreate(BaseModel):
    title: Optional[str] = Field("New Conversation", max_length=255)
    original_complaint: Optional[str] = Field(None, max_length=COMPLAINT_MAX_CHARS)


class ConversationRename(BaseModel):
    title: str = Field(..., max_length=255)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return _stripped(value, 1, "Title")


class ConversationOut(BaseModel):
    id: int
    title: str
    original_complaint: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = 0

    class Config:
        from_attributes = True


class ConversationDetail(ConversationOut):
    messages: List[MessageOut] = []


# ---------------------------------------------------------------------------
# Chat / Pipeline
# ---------------------------------------------------------------------------

class ComplaintRequest(BaseModel):
    complaint: str = Field(..., max_length=COMPLAINT_MAX_CHARS)
    conversation_id: Optional[int] = None

    @field_validator("complaint")
    @classmethod
    def _complaint(cls, value: str) -> str:
        return _stripped(value, COMPLAINT_MIN_CHARS, "Complaint")


class FollowupRequest(BaseModel):
    followup_question: str = Field(..., max_length=FOLLOWUP_MAX_CHARS)
    conversation_id: int

    @field_validator("followup_question")
    @classmethod
    def _question(cls, value: str) -> str:
        return _stripped(value, 2, "Question")


class AnswerResponse(BaseModel):
    answer: str
    sources: List[Any] = []
    conversation_id: int
    message_id: Optional[int] = None


class DraftExport(BaseModel):
    text: str = Field(..., max_length=20000)
    format: Literal["txt", "docx", "pdf"]

    @field_validator("text")
    @classmethod
    def _text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The draft is empty")
        return value


class DiagnosticsRequest(BaseModel):
    query: str = Field(..., max_length=COMPLAINT_MAX_CHARS)
    k: int = Field(5, ge=1, le=15)

    @field_validator("query")
    @classmethod
    def _query(cls, value: str) -> str:
        return _stripped(value, 3, "Query")


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

class AdminStats(BaseModel):
    total_users: int
    total_conversations: int
    total_messages: int
    chroma_document_count: int


class DocumentInfo(BaseModel):
    filename: str
    document_title: str
    short_name: str
    source_type: str
    issuing_authority: str
    effective_date: str
    source_page: str
    chunk_count: int
