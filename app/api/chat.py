
from uuid import UUID
import logging

from pydantic import BaseModel, Field, ConfigDict, field_validator
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.database import get_db
from app.db.models import User, Conversation
from app.agent.graph import run_agent


router = APIRouter(prefix="/api", tags=["Genie Chat"])


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None

    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Message cannot be empty")

        return value


@router.post("/chat")
def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        # Retrieve only a conversation owned by this authenticated user.
        if request.conversation_id:
            conversation = (
                db.query(Conversation)
                .filter(
                    Conversation.id == request.conversation_id,
                    Conversation.user_id == current_user.id,
                )
                .with_for_update()
                .first()
            )

            if conversation is None:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found",
                )

        else:
            conversation = Conversation(
                user_id=current_user.id,
                messages=[],
                pending_confirmation_id=None,
                high_value_confirmation_pending=False,
            )

            db.add(conversation)
            db.flush()

        # History comes from the database, never from the client.
        messages = list(conversation.messages or [])

        messages.append({
            "role": "user",
            "content": request.message,
        })

        # Run the agent using trusted conversation state.
        result = run_agent(
            messages=messages,
            user_id=str(current_user.id),
            pending_confirmation_id=(
                conversation.pending_confirmation_id
            ),
            high_value_confirmation_pending=(
                conversation.high_value_confirmation_pending
            ),
        )

        updated_messages = result["messages"]

        final_message = next(
            (
                message
                for message in reversed(updated_messages)
                if message.get("role") == "assistant"
                and not message.get("tool_calls")
            ),
            None,
        )

        if final_message is None:
            raise HTTPException(
                status_code=500,
                detail="Agent did not produce a response",
            )

        # Persist updated conversation history and confirmation state.
        conversation.messages = updated_messages

        conversation.pending_confirmation_id = (
            result.get("pending_confirmation_id")
        )

        conversation.high_value_confirmation_pending = (
            result.get("high_value_confirmation_pending", False)
        )

        db.commit()

        return {
            "reply": final_message.get("content") or "",
            "conversation_id": str(conversation.id),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logging.exception("Genie chat request failed")

        raise HTTPException(
            status_code=500,
            detail="Genie could not process your message",
        )
