from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import ChatMessage


def get_chat_history(db: Session, session_id: str):
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.asc())
        .all()
    )

    return [
        {
            "role": message.role,
            "content": message.content,
            "filename": message.filename,
            "created_at": (
                message.created_at.isoformat()
                if message.created_at
                else None
            ),
        }
        for message in messages
    ]


def add_message(
    db: Session,
    session_id: str,
    role: str,
    content: str,
    filename: str | None = None,
):
    message = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        filename=filename,
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def clear_chat_history(db: Session, session_id: str):
    deleted = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .delete(synchronize_session=False)
    )

    db.commit()

    return deleted


def get_sessions(db: Session, limit: int = 50):
    rows = (
        db.query(
            ChatMessage.session_id,
            func.count(ChatMessage.id).label("messages"),
            func.max(ChatMessage.created_at).label("last_message_at"),
        )
        .group_by(ChatMessage.session_id)
        .order_by(func.max(ChatMessage.id).desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "session_id": row.session_id,
            "messages": row.messages,
            "last_message_at": (
                row.last_message_at.isoformat()
                if row.last_message_at
                else None
            ),
        }
        for row in rows
    ]
