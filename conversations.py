from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import User, Conversation, ConversationStatus, Message, MessageSender
from app.schemas.crm import ConversationOut

router = APIRouter(prefix="/conversations", tags=["CRM - Conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Conversation).filter(Conversation.tenant_id == user.tenant_id)
    if status:
        query = query.filter(Conversation.status == status)
    return query.order_by(Conversation.created_at.desc()).all()


@router.post("/{conversation_id}/take-over", response_model=ConversationOut)
def take_over_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """يستخدمها موظف بشري لتولّي محادثة يدوياً وإيقاف رد الـ AI عليها."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.tenant_id == user.tenant_id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="المحادثة غير موجودة")

    conv.status = ConversationStatus.handed_to_human
    db.commit()
    db.refresh(conv)
    return conv


@router.post("/{conversation_id}/reply", response_model=ConversationOut)
def human_reply(
    conversation_id: str,
    content: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """رد يدوي من موظف بشري على محادثة تم تحويلها له (الإرسال الفعلي عبر Graph API
    يُترك للفرونت إند/خدمة منفصلة في النسخة الكاملة؛ هنا يُسجَّل الرد فقط)."""
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.tenant_id == user.tenant_id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="المحادثة غير موجودة")

    db.add(Message(conversation_id=conv.id, sender=MessageSender.human_agent, content=content))
    db.commit()
    db.refresh(conv)
    return conv
