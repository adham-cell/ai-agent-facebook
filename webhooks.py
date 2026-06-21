from fastapi import APIRouter, Request, Query, HTTPException, Response

from app.config import settings
from app.services.facebook_service import verify_webhook_signature
from app.tasks.process_webhook import process_facebook_webhook_event

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.get("/facebook")
def verify_facebook_webhook(
    hub_mode: str = Query(..., alias="hub.mode"),
    hub_verify_token: str = Query(..., alias="hub.verify_token"),
    hub_challenge: str = Query(..., alias="hub.challenge"),
):
    """خطوة التحقق التي تطلبها Meta عند ضبط الـ Webhook في إعدادات التطبيق."""
    if hub_mode == "subscribe" and hub_verify_token == settings.FACEBOOK_WEBHOOK_VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="فشل التحقق من الـ Webhook")


@router.post("/facebook")
async def receive_facebook_webhook(request: Request):
    """
    يستقبل كل أحداث Messenger والتعليقات، يتحقق من التوقيع، ثم يُحوّل المعالجة
    لمهمة Celery في الخلفية ويرد فوراً بـ 200 (Meta تتطلب رداً خلال ثوانٍ معدودة).
    """
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")

    if not verify_webhook_signature(settings.FACEBOOK_APP_SECRET, raw_body, signature):
        raise HTTPException(status_code=403, detail="توقيع الطلب غير صالح")

    payload = await request.json()
    process_facebook_webhook_event.delay(payload)
    return {"status": "received"}
