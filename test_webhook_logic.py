"""
اختبار منطقي (وليس عبر الشبكة الفعلية) لمسار:
Webhook payload -> _handle_messenger_event / _handle_comment_event -> DB
نستخدم Mock لكل من OpenAI و Facebook Graph API حتى نختبر منطق التنسيق فقط.
"""
import os
import sys
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg2://postgres:postgres@localhost:5432/social_ai_employee_test")
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("OPENAI_API_KEY", "sk-test")
os.environ.setdefault("FACEBOOK_APP_SECRET", "test")

sys.path.insert(0, os.getcwd())

from cryptography.fernet import Fernet
os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()

from app.database import SessionLocal
from app.models import Tenant, FacebookPage, Customer, Conversation, Lead, Order, Comment
from app.core.security import encrypt_token
from app.tasks.process_webhook import process_facebook_webhook_event

db = SessionLocal()

# تنظيف بيانات أي تشغيل سابق
db.query(Order).delete()
db.query(Lead).delete()
db.query(Comment).delete()
db.query(Conversation).delete()
db.query(Customer).delete()
db.query(FacebookPage).delete()
db.query(Tenant).delete()
db.commit()

tenant = Tenant(name="Mock Brand", slug="mock-brand")
db.add(tenant)
db.flush()

page = FacebookPage(
    tenant_id=tenant.id,
    page_id="123456",
    page_name="Mock Brand Page",
    access_token_encrypted=encrypt_token("FAKE_PAGE_TOKEN"),
    brand_context="نبيع كريمات عناية بالبشرة. أسعار من 150 إلى 400 جنيه.",
)
db.add(page)
db.commit()
db.close()

# ---------- Mock 1: محادثة Messenger تنتهي بإنشاء Lead ----------
mock_messenger_response = {
    "reply_text": "تمام! الكريم المرطب سعره 200 جنيه، حابب أسجلّك كعميل مهتم؟",
    "tool_calls": [
        {"name": "create_lead", "arguments": {"interest_product": "كريم مرطب", "estimated_value": 200, "lead_status": "hot"}}
    ],
}

messenger_payload = {
    "entry": [
        {
            "id": "123456",
            "messaging": [
                {"sender": {"id": "PSID_001"}, "message": {"text": "عايز اعرف سعر الكريم المرطب"}}
            ],
        }
    ]
}

with patch("app.tasks.process_webhook.run_messenger_agent", return_value=mock_messenger_response), \
     patch("app.services.facebook_service.FacebookService.send_messenger_text", return_value={"recipient_id": "PSID_001"}):
    process_facebook_webhook_event(messenger_payload)

# ---------- Mock 2: تعليق يصنَّف purchase_intent وتُولَّد رسالة رد ----------
mock_comment_response = {
    "classification": "purchase_intent",
    "sentiment": "positive",
    "should_hide": False,
    "should_escalate_to_human": False,
    "suggested_reply": "أهلاً بيك! ابعتلنا واتساب علشان نأكد طلبك ❤️",
}

comment_payload = {
    "entry": [
        {
            "id": "123456",
            "changes": [
                {
                    "field": "feed",
                    "value": {
                        "item": "comment",
                        "comment_id": "CMT_001",
                        "post_id": "POST_001",
                        "message": "عايز اطلب الكريم ده دلوقتي",
                        "from": {"name": "سارة أحمد"},
                    },
                }
            ],
        }
    ]
}

with patch("app.tasks.process_webhook.classify_and_draft_reply", return_value=mock_comment_response), \
     patch("app.services.facebook_service.FacebookService.reply_to_comment", return_value={"id": "REPLY_001"}):
    process_facebook_webhook_event(comment_payload)

# ---------- التحقق من النتائج ----------
db = SessionLocal()
print("== Customers ==", db.query(Customer).count())
print("== Conversations ==", db.query(Conversation).count())
print("== Leads ==", db.query(Lead).count())
for lead in db.query(Lead).all():
    print("  Lead:", lead.status, lead.score, lead.interest_product, lead.estimated_value)
print("== Comments ==", db.query(Comment).count())
for c in db.query(Comment).all():
    print("  Comment:", c.classification, c.status, "->", c.ai_reply)

assert db.query(Customer).count() == 2, "يجب إنشاء عميلين (واحد من ماسنجر وواحد من التعليق)"
assert db.query(Lead).count() == 2, "يجب إنشاء Lead من المحادثة و Lead آخر من التعليق (purchase_intent)"
assert db.query(Comment).count() == 1
print("\n✅ كل الاختبارات نجحت - منطق التنسيق (Orchestration) يعمل بشكل صحيح")
db.close()
