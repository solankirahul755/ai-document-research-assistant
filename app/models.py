from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.database import Base, utcnow


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)

    session_id = Column(String, index=True, nullable=False)

    role = Column(String, nullable=False)

    content = Column(Text, nullable=False)

    filename = Column(String, nullable=True)

    created_at = Column(DateTime, default=utcnow, index=True)


class Document(Base):
    """Metadata for every PDF that has been uploaded and indexed."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("filename", name="uq_documents_filename"),
    )

    id = Column(Integer, primary_key=True, index=True)

    filename = Column(String, index=True, nullable=False)

    pages = Column(Integer, default=0)

    chunks = Column(Integer, default=0)

    size_bytes = Column(Integer, default=0)

    status = Column(String, default="indexed")

    error = Column(Text, nullable=True)

    uploaded_at = Column(DateTime, default=utcnow)

    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
