"""
crud.py
-------
Database CRUD operations. All queries enforce user ownership.
"""

import json
from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.database import Conversation, Message, User
from backend import auth as auth_utils


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def normalise_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Case-insensitive lookup, so one address cannot register twice."""
    return db.query(User).filter(func.lower(User.email) == normalise_email(email)).first()


def get_user_by_id(db: Session, user_id: int) -> Optional[User]:
    return db.query(User).filter(User.id == user_id).first()


def create_user(db: Session, email: str, username: str, password: str, is_admin: bool = False) -> User:
    hashed = auth_utils.hash_password(password)
    user = User(
        email=normalise_email(email),
        username=username,
        hashed_password=hashed,
        is_admin=is_admin,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_last_login(db: Session, user: User):
    user.last_login = datetime.utcnow()
    db.commit()


def get_all_users(db: Session) -> List[User]:
    return db.query(User).order_by(User.created_at.desc()).all()


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

def create_conversation(db: Session, user_id: int, title: str, original_complaint: Optional[str] = None) -> Conversation:
    conv = Conversation(user_id=user_id, title=title, original_complaint=original_complaint)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_conversation(db: Session, conversation_id: int, user_id: int) -> Optional[Conversation]:
    """Get conversation only if it belongs to the given user."""
    return db.query(Conversation).filter(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id
    ).first()


def get_user_conversations(db: Session, user_id: int, search: Optional[str] = None) -> List[Conversation]:
    """
    Return a user's conversations, most recently updated first.

    `search` matches the title, the original complaint, or any message text.
    The user_id filter is always applied first, so search cannot cross users.
    """
    query = db.query(Conversation).filter(Conversation.user_id == user_id)
    term = (search or "").strip()
    if term:
        # autoescape treats % and _ typed by the user as ordinary characters.
        query = query.filter(
            or_(
                Conversation.title.icontains(term, autoescape=True),
                Conversation.original_complaint.icontains(term, autoescape=True),
                Conversation.messages.any(Message.content.icontains(term, autoescape=True)),
            )
        )
    return query.order_by(Conversation.updated_at.desc(), Conversation.id.desc()).all()


def find_unanswered_conversation(db: Session, user_id: int, complaint: str) -> Optional[Conversation]:
    """
    Find this user's conversation for the same complaint that never got a reply.

    Resubmitting after a failure reuses it instead of creating a duplicate.
    """
    candidates = (
        db.query(Conversation)
        .filter(Conversation.user_id == user_id, Conversation.original_complaint == complaint)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    for conv in candidates:
        if not any(m.role == "assistant" for m in conv.messages):
            return conv
    return None


def rename_conversation(db: Session, conversation_id: int, user_id: int, new_title: str) -> Optional[Conversation]:
    conv = get_conversation(db, conversation_id, user_id)
    if not conv:
        return None
    conv.title = new_title
    conv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(conv)
    return conv


def delete_conversation(db: Session, conversation_id: int, user_id: int) -> bool:
    conv = get_conversation(db, conversation_id, user_id)
    if not conv:
        return False
    db.delete(conv)
    db.commit()
    return True


def touch_conversation(db: Session, conversation_id: int):
    """Update the updated_at timestamp."""
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if conv:
        conv.updated_at = datetime.utcnow()
        db.commit()


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------

def add_message(
    db: Session,
    conversation_id: int,
    role: str,
    content: str,
    sources: Optional[list] = None,
) -> Message:
    sources_json = json.dumps(sources) if sources else None
    msg = Message(
        conversation_id=conversation_id,
        role=role,
        content=content,
        sources_json=sources_json,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    touch_conversation(db, conversation_id)
    return msg


def get_conversation_messages(db: Session, conversation_id: int, user_id: int) -> List[Message]:
    """Get messages only if the conversation belongs to the user."""
    conv = get_conversation(db, conversation_id, user_id)
    if not conv:
        return []
    return conv.messages


# ---------------------------------------------------------------------------
# Admin / Stats
# ---------------------------------------------------------------------------

def get_total_users(db: Session) -> int:
    return db.query(func.count(User.id)).scalar()


def get_total_conversations(db: Session) -> int:
    return db.query(func.count(Conversation.id)).scalar()


def get_total_messages(db: Session) -> int:
    return db.query(func.count(Message.id)).scalar()
