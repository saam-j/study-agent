
"""RAG chat service using Ollama, Nomic embeddings and Qwen."""
from __future__ import annotations

import logging
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import ChatMessage, ChatSession, Subject
from app.services.embeddings import get_embedding_provider
from app.services.retrieval import search_chunks

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 10


class ChatServiceError(Exception):
    """Raised when chat generation fails."""


def generate_chat_response(
    db: Session,
    *,
    user_id: uuid.UUID,
    message: str,
    session_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
    document_id: uuid.UUID | None = None,
    teaching_mode: str = "lecture",
) -> dict:
    settings = get_settings()

    # Validate subject ownership if a subject was supplied.
    if subject_id:
        subject = db.scalar(
            select(Subject).where(
                Subject.id == subject_id,
                Subject.user_id == user_id,
            )
        )
        if subject is None:
            raise ValueError("Subject not found")

    # Find an existing session or create a new one.
    if session_id:
        chat_session = db.scalar(
            select(ChatSession).where(
                ChatSession.id == session_id,
                ChatSession.user_id == user_id,
            )
        )
        if chat_session is None:
            raise ValueError("Chat session not found")

        if subject_id and chat_session.subject_id != subject_id:
            raise ValueError("This session belongs to a different subject")
    else:
        chat_session = ChatSession(
            user_id=user_id,
            subject_id=subject_id,
            title=message[:60],
            teaching_mode=teaching_mode,
        )
        db.add(chat_session)
        db.commit()
        db.refresh(chat_session)

    effective_subject_id = subject_id or chat_session.subject_id

    # Load recent conversation history before saving the new message.
    history = db.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.session_id == chat_session.id,
            ChatMessage.user_id == user_id,
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(MAX_HISTORY_MESSAGES)
    ).all()

    history.reverse()

    # Save the user's message.
    user_message = ChatMessage(
        session_id=chat_session.id,
        user_id=user_id,
        role="user",
        content=message,
        sources=[],
    )
    db.add(user_message)
    db.commit()

    # Generate the question embedding.
    try:
        embedding_provider = get_embedding_provider()
        query_embedding = embedding_provider.embed_one(message)

        # Retrieve relevant chunks from the user's uploaded documents.
        chunks = search_chunks(
            db,
            user_id=user_id,
            query_embedding=query_embedding,
            query_text=message,
            top_k=settings.retrieval_top_k,
            subject_id=effective_subject_id,
            document_id=document_id,
            hybrid=settings.hybrid_search,
        )

        # Build context and source metadata.
        context_parts = []
        sources = []

        for index, chunk in enumerate(chunks, start=1):
            context_parts.append(
                f"[Source {index}: {chunk.document_name}, "
                f"page {chunk.page_number or 'Unknown'}]\n"
                f"{chunk.content}"
            )

            sources.append({
                "chunk_id": str(chunk.chunk_id),
                "document_id": str(chunk.document_id),
                "document_name": chunk.document_name,
                "page_number": chunk.page_number,
                "heading": chunk.heading,
            })

        context = "\n\n".join(context_parts)

        if context:
            context_instruction = (
                "Use the following retrieved study material as your primary "
                "source. Cite sources using their labels, such as [Source 1]. "
                "If the material does not answer something, clearly say so "
                "instead of inventing information.\n\n"
                f"{context}"
            )
        else:
            context_instruction = (
                "No relevant material was found in the user's uploaded notes. "
                "You may answer using general knowledge, but clearly tell the "
                "user that the answer is not grounded in their uploaded notes."
            )

        mode_instructions = {
            "lecture": "Teach clearly and progressively, like a lecturer.",
            "simple": "Explain in beginner-friendly language with simple examples.",
            "exam": "Focus on exam-relevant points, definitions and structured answers.",
            "socratic": "Guide the learner with questions and hints rather than immediately giving every answer.",
        }

        system_prompt = f"""You are an intelligent personal study tutor.

Teaching style:
{mode_instructions.get(chat_session.teaching_mode, mode_instructions["lecture"])}

Rules:
- Be accurate, clear and educational.
- Use headings and examples when useful.
- Never fabricate citations or claim something came from notes when it did not.
- Distinguish retrieved material from general knowledge.

Study context:
{context_instruction}
"""

        # Build the conversation sent to Qwen.
        ollama_messages = [{"role": "system", "content": system_prompt}]

        for previous in history:
            if previous.role in ("user", "assistant"):
                ollama_messages.append({
                    "role": previous.role,
                    "content": previous.content,
                })

        ollama_messages.append({
            "role": "user",
            "content": message,
        })

        # Generate the answer using Qwen through Ollama.
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json={
                "model": settings.ollama_chat_model,
                "messages": ollama_messages,
                "stream": False,
            },
            timeout=settings.ollama_timeout_seconds,
        )
        response.raise_for_status()

        answer = response.json().get("message", {}).get("content", "").strip()

        if not answer:
            raise ChatServiceError("Ollama returned an empty response")

        # Persist the assistant response and its sources.
        assistant_message = ChatMessage(
            session_id=chat_session.id,
            user_id=user_id,
            role="assistant",
            content=answer,
            sources=sources,
        )
        db.add(assistant_message)
        db.commit()
        db.refresh(assistant_message)

        return {
            "session_id": chat_session.id,
            "message_id": assistant_message.id,
            "answer": answer,
            "sources": sources,
        }

    except ChatServiceError:
        db.rollback()
        raise
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        db.rollback()
        logger.exception("Chat generation failed")
        raise ChatServiceError(
            "Could not generate a response. Check the Ollama server and model."
        ) from exc
    except Exception as exc:
        db.rollback()
        logger.exception("Unexpected chat service error")
        raise ChatServiceError("An unexpected error occurred during chat") from exc

