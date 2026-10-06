from sqlalchemy.orm import Session

from app.models import ChatMessage


def get_chat_history(
    db: Session,
    session_id: str
):
    messages = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.session_id == session_id
        )
        .order_by(ChatMessage.id.asc())
        .all()
    )

    return [
        {
            "role": message.role,
            "content": message.content
        }
        for message in messages
    ]


def add_message(
    db: Session,
    session_id: str,
    role: str,
    content: str,
    filename: str | None = None
):
    message = ChatMessage(
        session_id=session_id,
        role=role,
        content=content,
        filename=filename
    )

    db.add(message)
    db.commit()
    db.refresh(message)

    return message


def clear_chat_history(
    db: Session,
    session_id: str
):
    (
        db.query(ChatMessage)
        .filter(
            ChatMessage.session_id == session_id
        )
        .delete()
    )

    db.commit()