"""
main.py
-------
FastAPI backend for ConsumerGuard AI.

Endpoints:
  GET  /api/health
  GET  /api/sources                       public knowledge-base catalogue
  POST /api/auth/register
  POST /api/auth/login
  POST /api/auth/admin-login              administrators only
  POST /api/auth/logout
  GET  /api/auth/session                  current user, or null
  GET  /api/auth/me
  GET  /api/conversations                 ?q= searches titles and messages
  POST /api/conversations
  GET  /api/conversations/{id}
  PUT  /api/conversations/{id}/rename
  DELETE /api/conversations/{id}
  POST /api/chat/analyse
  POST /api/chat/followup
  POST /api/drafts/export                 complaint draft as txt, docx or pdf
  GET  /api/admin/stats                   (admin only)
  GET  /api/admin/documents               (admin only)
  POST /api/admin/documents               (admin only) upload
  DELETE /api/admin/documents/{filename}  (admin only)
  GET  /api/admin/users                   (admin only)
  POST /api/admin/reingest                (admin only)
  POST /api/admin/fetch-sources           (admin only)
  POST /api/admin/diagnostics             (admin only)
  POST /api/admin/create-admin            (requires ADMIN_SETUP_KEY)

Admins can see account records and counts, never anyone's conversations.

The React website (frontend/react/) is served from this same server. It signs in with
an HttpOnly cookie; other API clients send "Authorization: Bearer <token>".

Run with:
    uvicorn backend.main:app --host 127.0.0.1 --port 8000
"""

import json
import logging
import os
import secrets
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

from fastapi import (
    Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

# Allow importing app modules from project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import citations
from app.errors import GenerationError, PipelineError, classify_generation_error
from backend import crud, exports, knowledge, schemas, web
from backend.auth import (
    ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token, decode_access_token, verify_password,
)
from backend.database import get_db, init_db
from backend.titles import make_title

log = logging.getLogger("consumerguard")

# An identical complaint answered this recently is treated as a double submit.
_DUPLICATE_WINDOW = timedelta(seconds=60)

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(
    title="ConsumerGuard AI API",
    description="Backend API for ConsumerGuard AI — Indian Consumer Rights Assistant",
    version="3.0.0",
)

# The Streamlit server calls this API directly, so browsers only need local access.
_origins = os.environ.get(
    "CONSUMERGUARD_CORS_ORIGINS", "http://localhost:8501,http://127.0.0.1:8501"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialise database on startup
init_db()

security = HTTPBearer(auto_error=False)

SESSION_COOKIE = "cg_token"
# The website adds this header to every request. Another site cannot add it
# without permission (CORS), so it blocks cross-site requests that ride on the cookie.
CLIENT_HEADER = "x-requested-with"
CLIENT_VALUE = "ConsumerGuard"


def _error(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


@app.exception_handler(SQLAlchemyError)
def database_error(_request: Request, exc: SQLAlchemyError):
    log.error("Database error", exc_info=exc)
    return JSONResponse(status_code=503, content={"detail": {
        "code": "database_error",
        "message": "Your data could not be read or saved. Please try again.",
    }})


@app.exception_handler(knowledge.KnowledgeError)
def knowledge_error(_request: Request, exc: knowledge.KnowledgeError):
    return JSONResponse(status_code=exc.status, content={"detail": {
        "code": "knowledge_base", "message": exc.message,
    }})


# ---------------------------------------------------------------------------
# Dependency: get current user from JWT
# ---------------------------------------------------------------------------

def _from_website(request: Request) -> bool:
    return request.headers.get(CLIENT_HEADER) == CLIENT_VALUE


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
):
    if credentials:
        token = credentials.credentials
    else:
        token = request.cookies.get(SESSION_COOKIE)
        if not token:
            raise HTTPException(status_code=401, detail="Please sign in")
        if request.method not in ("GET", "HEAD", "OPTIONS") and not _from_website(request):
            raise HTTPException(status_code=403, detail="Request refused")
    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    user = crud.get_user_by_id(db, int(user_id))
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def require_admin(user=Depends(get_current_user)):
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

def _token_response(user) -> schemas.TokenResponse:
    return schemas.TokenResponse(
        access_token=create_access_token({"sub": str(user.id)}),
        user_id=user.id,
        username=user.username,
        email=user.email,
        is_admin=user.is_admin,
    )


def _register_user(db: Session, payload: schemas.UserRegister, is_admin: bool = False):
    if crud.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=409, detail="Email already registered")
    try:
        return crud.create_user(db, payload.email, payload.username, payload.password, is_admin=is_admin)
    except IntegrityError:  # two registrations for one address at the same moment
        db.rollback()
        raise HTTPException(status_code=409, detail="Email already registered")


def _signed_in(user, request: Request, response: Response) -> schemas.TokenResponse:
    """Return the token, and give the website its sign-in cookie."""
    result = _token_response(user)
    if _from_website(request):
        response.set_cookie(
            SESSION_COOKIE, result.access_token,
            max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60, path="/api",
            httponly=True, samesite="strict", secure=request.url.scheme == "https",
        )
    return result


def _authenticate(db: Session, payload: schemas.UserLogin):
    user = crud.get_user_by_email(db, payload.email)
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated")
    return user


@app.post("/api/auth/register", response_model=schemas.TokenResponse, status_code=201)
def register(
    payload: schemas.UserRegister, request: Request, response: Response,
    db: Session = Depends(get_db),
):
    return _signed_in(_register_user(db, payload), request, response)


@app.post("/api/auth/login", response_model=schemas.TokenResponse)
def login(
    payload: schemas.UserLogin, request: Request, response: Response,
    db: Session = Depends(get_db),
):
    user = _authenticate(db, payload)
    crud.update_last_login(db, user)
    return _signed_in(user, request, response)


@app.post("/api/auth/admin-login", response_model=schemas.TokenResponse)
def admin_login(
    payload: schemas.UserLogin, request: Request, response: Response,
    db: Session = Depends(get_db),
):
    """Sign in from the administrator page; other accounts are not signed in."""
    user = _authenticate(db, payload)
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="This account does not have administrator access")
    crud.update_last_login(db, user)
    return _signed_in(user, request, response)


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    if not _from_website(request):
        raise HTTPException(status_code=403, detail="Request refused")
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, samesite="strict")


@app.get("/api/auth/session", response_model=schemas.SessionOut)
def current_session(request: Request, db: Session = Depends(get_db)):
    """The signed-in user, or null. Never fails for a visitor who is not signed in."""
    try:
        user = get_current_user(request, None, db)
    except HTTPException:
        return schemas.SessionOut(user=None)
    return schemas.SessionOut(user=schemas.UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=schemas.UserOut)
def me(user=Depends(get_current_user)):
    return user


# ---------------------------------------------------------------------------
# Conversation routes
# ---------------------------------------------------------------------------

def _conversation_out(conv) -> schemas.ConversationOut:
    return schemas.ConversationOut(
        id=conv.id,
        title=conv.title,
        original_complaint=conv.original_complaint,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(conv.messages),
    )


def _owned_conversation(db: Session, conversation_id: int, user_id: int):
    conv = crud.get_conversation(db, conversation_id, user_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


def _passages(sources_json: Optional[str]) -> list:
    try:
        sources = json.loads(sources_json or "[]")
        return [p for s in sources for p in s.get("passages", [])]
    except (ValueError, TypeError, AttributeError):
        return []


def _messages_out(messages) -> List[schemas.MessageOut]:
    """Messages with grounding warnings for each answer."""
    result, earlier = [], []
    for message in messages:
        out = schemas.MessageOut.model_validate(message)
        if message.role == "assistant":
            passages = _passages(message.sources_json)
            if not passages:
                out.context_quality = "none"
            else:
                distances = [p["distance"] for p in passages if p.get("distance") is not None]
                weak = bool(distances) and min(distances) > citations.WEAK_DISTANCE
                out.context_quality = "weak" if weak else "ok"
                out.unverified_references = citations.unverified_references(
                    message.content,
                    [p.get("excerpt", "") for p in passages] + earlier,
                    [(p.get("section_label"), p.get("section")) for p in passages if p.get("section")],
                )
                earlier += [p.get("excerpt", "") for p in passages]
        result.append(out)
    return result


@app.get("/api/conversations", response_model=List[schemas.ConversationOut])
def list_conversations(
    q: Optional[str] = Query(None, max_length=200),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [_conversation_out(c) for c in crud.get_user_conversations(db, user.id, q)]


@app.post("/api/conversations", response_model=schemas.ConversationOut, status_code=201)
def create_conversation(
    payload: schemas.ConversationCreate,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    title = (payload.title or "").strip() or "New Conversation"
    if title == "New Conversation" and payload.original_complaint:
        title = make_title(payload.original_complaint)
    conv = crud.create_conversation(db, user.id, title, payload.original_complaint)
    return _conversation_out(conv)


@app.get("/api/conversations/{conversation_id}", response_model=schemas.ConversationDetail)
def get_conversation(
    conversation_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _owned_conversation(db, conversation_id, user.id)
    messages = _messages_out(conv.messages)
    return schemas.ConversationDetail(
        **_conversation_out(conv).model_dump(),
        messages=messages,
    )


@app.put("/api/conversations/{conversation_id}/rename", response_model=schemas.ConversationOut)
def rename_conversation(
    conversation_id: int,
    payload: schemas.ConversationRename,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = crud.rename_conversation(db, conversation_id, user.id, payload.title)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return _conversation_out(conv)


@app.delete("/api/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: int,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not crud.delete_conversation(db, conversation_id, user.id):
        raise HTTPException(status_code=404, detail="Conversation not found")


# ---------------------------------------------------------------------------
# Chat / Pipeline routes
# ---------------------------------------------------------------------------

_in_flight: set = set()
_in_flight_lock = threading.Lock()


@contextmanager
def _single_flight(key):
    """Reject a second identical generation while the first is still running."""
    with _in_flight_lock:
        if key in _in_flight:
            raise _error(409, "in_progress", "This request is already being processed.")
        _in_flight.add(key)
    try:
        yield
    finally:
        with _in_flight_lock:
            _in_flight.discard(key)


def _load_pipeline():
    try:
        from app import pipeline
    except ValueError as exc:  # llm.py raises this when the API key is missing
        raise classify_generation_error(exc) from exc
    return pipeline


def _run_pipeline(conversation_id: int, call):
    """Run `call(pipeline)`, converting failures into safe HTTP errors."""
    try:
        return call(_load_pipeline())
    except PipelineError as exc:
        log.error("Pipeline failure (%s)", exc.code, exc_info=exc)
        raise _error(exc.status, exc.code, exc.user_message, conversation_id=conversation_id)
    except Exception as exc:
        log.error("Unexpected pipeline failure", exc_info=exc)
        raise _error(
            500, "internal_error",
            "Something went wrong while preparing the answer. Please try again.",
            conversation_id=conversation_id,
        )


def _save_answer(db: Session, conversation_id: int, user_id: int, result: dict) -> schemas.AnswerResponse:
    db.expire_all()  # the conversation may have been deleted while Gemini was working
    _owned_conversation(db, conversation_id, user_id)
    message = crud.add_message(db, conversation_id, "assistant", result["answer"], result["sources"])
    return schemas.AnswerResponse(
        answer=result["answer"],
        sources=result["sources"],
        conversation_id=conversation_id,
        message_id=message.id,
    )


def _recent_duplicate(db: Session, user_id: int, complaint: str) -> Optional[schemas.AnswerResponse]:
    """Return the answer already given for this exact complaint moments ago."""
    cutoff = datetime.utcnow() - _DUPLICATE_WINDOW
    for conv in crud.get_user_conversations(db, user_id):
        if conv.original_complaint != complaint or conv.created_at < cutoff:
            continue
        for message in conv.messages:
            if message.role == "assistant":
                return schemas.AnswerResponse(
                    answer=message.content,
                    sources=json.loads(message.sources_json or "[]"),
                    conversation_id=conv.id,
                    message_id=message.id,
                )
    return None


def _awaiting_reply(messages, content: str) -> bool:
    return bool(messages) and messages[-1].role == "user" and messages[-1].content == content


@app.post("/api/chat/analyse", response_model=schemas.AnswerResponse)
def analyse_complaint(
    payload: schemas.ComplaintRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = payload.complaint

    with _single_flight((user.id, "analyse", complaint)):
        if payload.conversation_id:
            conv = _owned_conversation(db, payload.conversation_id, user.id)
        else:
            duplicate = _recent_duplicate(db, user.id, complaint)
            if duplicate:
                return duplicate
            # Reuse a conversation left unanswered by an earlier failure.
            conv = crud.find_unanswered_conversation(db, user.id, complaint)

        # Save the user's side first, so it survives an AI or network failure.
        if conv is None:
            conv = crud.create_conversation(db, user.id, make_title(complaint), complaint)
        elif not conv.original_complaint:
            conv.original_complaint = complaint
            if conv.title == "New Conversation":
                conv.title = make_title(complaint)
            db.commit()
        conv_id = conv.id

        if not _awaiting_reply(conv.messages, complaint):
            crud.add_message(db, conv_id, "user", complaint)

        result = _run_pipeline(conv_id, lambda pipeline: pipeline.run(complaint))
        return _save_answer(db, conv_id, user.id, result)


@app.post("/api/chat/followup", response_model=schemas.AnswerResponse)
def followup_question(
    payload: schemas.FollowupRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = _owned_conversation(db, payload.conversation_id, user.id)
    question = payload.followup_question

    with _single_flight((user.id, "followup", conv.id)):
        messages = crud.get_conversation_messages(db, conv.id, user.id)
        if not any(m.role == "assistant" for m in messages):
            raise _error(
                409, "analysis_required",
                "Generate the initial analysis before asking follow-up questions.",
                conversation_id=conv.id,
            )

        retrying = _awaiting_reply(messages, question)
        history = [
            {"role": m.role, "content": m.content}
            for m in (messages[:-1] if retrying else messages)
        ]
        original_complaint = conv.original_complaint or ""
        conv_id = conv.id

        if not retrying:
            crud.add_message(db, conv_id, "user", question)

        result = _run_pipeline(conv_id, lambda pipeline: pipeline.run_followup(
            original_complaint=original_complaint,
            followup_question=question,
            chat_history=history,
        ))
        return _save_answer(db, conv_id, user.id, result)


# ---------------------------------------------------------------------------
# Complaint draft downloads
# ---------------------------------------------------------------------------

@app.post("/api/drafts/export")
def export_draft(payload: schemas.DraftExport, user=Depends(get_current_user)):
    content, media_type, filename = exports.export(payload.text, payload.format)
    return Response(
        content, media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Knowledge base (public, read-only)
# ---------------------------------------------------------------------------

def _knowledge_call(call):
    try:
        return call()
    except knowledge.KnowledgeError:
        raise
    except Exception as exc:
        log.error("Knowledge base error", exc_info=exc)
        raise _error(503, "knowledge_base", "The legal knowledge base is not available.")


@app.get("/api/sources")
def public_sources():
    """Catalogue of legal documents the assistant can cite."""
    return _knowledge_call(knowledge.list_documents)


# ---------------------------------------------------------------------------
# Admin routes
# ---------------------------------------------------------------------------

@app.get("/api/admin/stats", response_model=schemas.AdminStats)
def admin_stats(admin=Depends(require_admin), db: Session = Depends(get_db)):
    try:
        chroma_count = knowledge.chunk_count()
    except Exception as exc:
        log.error("Knowledge base unavailable", exc_info=exc)
        chroma_count = 0

    return schemas.AdminStats(
        total_users=crud.get_total_users(db),
        total_conversations=crud.get_total_conversations(db),
        total_messages=crud.get_total_messages(db),
        chroma_document_count=chroma_count,
    )


@app.get("/api/admin/documents")
def admin_documents(admin=Depends(require_admin)):
    """Return unique documents in the ChromaDB knowledge base."""
    return _knowledge_call(knowledge.list_documents)


@app.post("/api/admin/documents", status_code=201)
def admin_upload_document(
    file: UploadFile = File(...),
    document_title: str = Form(..., max_length=300),
    issuing_authority: str = Form("", max_length=300),
    effective_date: str = Form("", max_length=10),
    source_page: str = Form("", max_length=500),
    admin=Depends(require_admin),
):
    content = file.file.read(knowledge.MAX_UPLOAD_BYTES + 1)
    return _knowledge_call(lambda: knowledge.upload_document(
        file.filename or "", content, document_title,
        issuing_authority, effective_date, source_page,
    ))


@app.delete("/api/admin/documents/{filename}")
def admin_delete_document(filename: str, admin=Depends(require_admin)):
    return _knowledge_call(lambda: knowledge.delete_document(filename))


@app.get("/api/admin/users", response_model=List[schemas.UserOut])
def admin_users(admin=Depends(require_admin), db: Session = Depends(get_db)):
    return crud.get_all_users(db)


@app.post("/api/admin/reingest")
def admin_reingest(admin=Depends(require_admin)):
    """Back up ChromaDB, then rebuild the knowledge base from data/raw/."""
    return _knowledge_call(knowledge.reingest)


@app.post("/api/admin/fetch-sources")
def admin_fetch_sources(admin=Depends(require_admin)):
    """Download the approved official documents listed in the source manifest."""
    return _knowledge_call(knowledge.fetch_sources)


@app.post("/api/admin/diagnostics")
def admin_diagnostics(payload: schemas.DiagnosticsRequest, admin=Depends(require_admin)):
    """Show which passages retrieval returns for a query. Does not call Gemini."""
    return _knowledge_call(lambda: knowledge.diagnose(payload.query, payload.k))


@app.post("/api/admin/create-admin")
def create_admin_user(
    payload: schemas.UserRegister,
    x_admin_setup_key: str = Header(""),
    db: Session = Depends(get_db),
):
    """
    Create an administrator. Disabled unless ADMIN_SETUP_KEY is set, and the
    caller must send that key in the X-Admin-Setup-Key header.
    (scripts/create_admin.py is the simpler way to do this locally.)
    """
    setup_key = os.environ.get("ADMIN_SETUP_KEY", "")
    if not setup_key:
        raise HTTPException(status_code=403, detail="Admin creation is disabled")
    if not secrets.compare_digest(x_admin_setup_key.encode(), setup_key.encode()):
        raise HTTPException(status_code=403, detail="Invalid admin setup key")
    user = _register_user(db, payload, is_admin=True)
    return {"message": f"Admin user {user.email} created", "user_id": user.id}


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ConsumerGuard AI API"}


# ---------------------------------------------------------------------------
# Website (must stay last: it answers every address not matched above)
# ---------------------------------------------------------------------------

web.mount(app)
