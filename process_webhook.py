"""
هذا الملف هو قلب التنسيق (Orchestration) بين:
Facebook Webhook -> AI Agent (Comment/Messenger) -> Facebook Graph API + قاعدة البيانات

يُستدعى بشكل غير متزامن عبر Celery حتى يستطيع endpoint الـ webhook الرد فوراً لـ Meta.
"""
import random
import string

from app.core.celery_app import celery_app
from app.core.security import decrypt_token
from app.database import SessionLocal
from app.models import (
    FacebookPage, Comment, CommentClassification, CommentStatus,
    Customer, CustomerSource,
    Lead, LeadStatus,
    Conversation, ConversationChannel, ConversationStatus,
    Message, MessageSender,
    Order, OrderStatus,
)
from app.services.facebook_service import FacebookService
from app.services.comment_agent import classify_and_draft_reply
from app.services.messenger_agent import run_messenger_agent
from app.services.lead_scoring import score_for_status


def _generate_order_number() -> str:
    return "ORD-" + "".join(random.choices(string.digits, k=8))


@celery_app.task(name="process_facebook_webhook_event")
def process_facebook_webhook_event(payload: dict) -> None:
    """نقطة الدخول: تستقبل الـ payload الخام من Meta وتوزّعه حسب نوعه."""
    db = SessionLocal()
    try:
        for entry in payload.get("entry", []):
            page_id = entry.get("id")
            page = db.query(FacebookPage).filter(FacebookPage.page_id == page_id).first()
            if not page:
                continue  # صفحة غير متصلة بالمنصة - تجاهل

            # رسائل Messenger
            for messaging_event in entry.get("messaging", []):
                _handle_messenger_event(db, page, messaging_event)

            # تعليقات (feed changes)
            for change in entry.get("changes", []):
                if change.get("field") == "feed" and change.get("value", {}).get("item") == "comment":
                    _handle_comment_event(db, page, change["value"])
    finally:
        db.close()


def _handle_messenger_event(db, page: FacebookPage, event: dict) -> None:
    if not page.auto_reply_messenger:
        return

    sender_psid = event.get("sender", {}).get("id")
    text = event.get("message", {}).get("text")
    if not sender_psid or not text:
        return  # نتجاهل postbacks/attachments في الـ MVP

    customer = (
        db.query(Customer)
        .filter(Customer.tenant_id == page.tenant_id, Customer.facebook_psid == sender_psid)
        .first()
    )
    if not customer:
        customer = Customer(
            tenant_id=page.tenant_id,
            facebook_psid=sender_psid,
            source=CustomerSource.facebook,
        )
        db.add(customer)
        db.flush()

    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.customer_id == customer.id,
            Conversation.channel == ConversationChannel.messenger,
            Conversation.status == ConversationStatus.open,
        )
        .first()
    )
    if not conversation:
        conversation = Conversation(
            tenant_id=page.tenant_id,
            customer_id=customer.id,
            channel=ConversationChannel.messenger,
        )
        db.add(conversation)
        db.flush()

    db.add(Message(conversation_id=conversation.id, sender=MessageSender.customer, content=text))
    db.commit()

    # بناء تاريخ المحادثة لتمريره للـ AI Agent
    history = []
    for m in conversation.messages:
        role = "user" if m.sender == MessageSender.customer else "assistant"
        history.append({"role": role, "content": m.content})

    agent_result = run_messenger_agent(history, brand_context=page.brand_context or page.page_name)

    fb = FacebookService(decrypt_token(page.access_token_encrypted))

    if agent_result.get("reply_text"):
        fb.send_messenger_text(sender_psid, agent_result["reply_text"])
        db.add(Message(conversation_id=conversation.id, sender=MessageSender.ai, content=agent_result["reply_text"]))

    for call in agent_result.get("tool_calls", []):
        _execute_tool_call(db, page, customer, conversation, call)

    db.commit()


def _execute_tool_call(db, page: FacebookPage, customer: Customer, conversation: Conversation, call: dict) -> None:
    name, args = call["name"], call["arguments"]

    if name == "create_lead":
        status = args.get("lead_status", "warm")
        lead = Lead(
            tenant_id=page.tenant_id,
            customer_id=customer.id,
            status=LeadStatus(status),
            score=score_for_status(status),
            interest_product=args.get("interest_product"),
            estimated_value=args.get("estimated_value"),
        )
        db.add(lead)

    elif name == "create_order":
        items = args.get("items", [])
        total = sum(i.get("qty", 1) * i.get("price", 0) for i in items)
        order = Order(
            tenant_id=page.tenant_id,
            customer_id=customer.id,
            order_number=_generate_order_number(),
            items=items,
            total_price=total,
            customer_name=args.get("customer_name", ""),
            customer_phone=args.get("customer_phone", ""),
            customer_address=args.get("customer_address"),
            status=OrderStatus.pending,
        )
        db.add(order)
        # TODO: مزامنة الطلب مع Google Sheets (راجع docs/ARCHITECTURE.md -> Google Sheets Integration)

    elif name == "escalate_to_human":
        conversation.status = ConversationStatus.handed_to_human


def _handle_comment_event(db, page: FacebookPage, value: dict) -> None:
    if not page.auto_reply_comments:
        return

    comment_id = value.get("comment_id")
    post_id = value.get("post_id")
    message_text = value.get("message", "")
    commenter_name = value.get("from", {}).get("name")

    if not comment_id or db.query(Comment).filter(Comment.fb_comment_id == comment_id).first():
        return  # تكرار أو بيانات ناقصة

    ai_result = classify_and_draft_reply(message_text, brand_context=page.brand_context or page.page_name)

    classification = ai_result.get("classification", "other")
    status = CommentStatus.new

    fb = FacebookService(decrypt_token(page.access_token_encrypted))

    if ai_result.get("should_hide"):
        fb.hide_comment(comment_id)
        status = CommentStatus.hidden
    elif ai_result.get("should_escalate_to_human"):
        status = CommentStatus.escalated
    elif ai_result.get("suggested_reply"):
        fb.reply_to_comment(comment_id, ai_result["suggested_reply"])
        status = CommentStatus.ai_replied

    db.add(
        Comment(
            tenant_id=page.tenant_id,
            facebook_page_id=page.id,
            fb_comment_id=comment_id,
            fb_post_id=post_id,
            commenter_name=commenter_name,
            content=message_text,
            classification=CommentClassification(classification)
            if classification in CommentClassification._value2member_map_
            else CommentClassification.other,
            ai_reply=ai_result.get("suggested_reply"),
            status=status,
        )
    )

    # نية شراء واضحة من خلال تعليق => إنشاء Lead حتى لو لم يبدأ محادثة Messenger
    if classification == "purchase_intent":
        customer = Customer(
            tenant_id=page.tenant_id,
            name=commenter_name,
            source=CustomerSource.facebook,
        )
        db.add(customer)
        db.flush()
        db.add(
            Lead(
                tenant_id=page.tenant_id,
                customer_id=customer.id,
                status=LeadStatus.warm,
                score=score_for_status("warm"),
            )
        )

    db.commit()
