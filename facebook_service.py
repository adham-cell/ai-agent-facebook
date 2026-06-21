"""
طبقة التكامل مع Facebook Graph API.
كل دالة هنا تتعامل مباشرة مع Meta API (Messenger Send API + Comments API).
"""
import hashlib
import hmac

import httpx

from app.config import settings


class FacebookService:
    def __init__(self, page_access_token: str):
        self.token = page_access_token
        self.base = settings.graph_api_base

    # ---------- Messenger ----------
    def send_messenger_text(self, recipient_psid: str, text: str) -> dict:
        url = f"{self.base}/me/messages"
        payload = {
            "recipient": {"id": recipient_psid},
            "messaging_type": "RESPONSE",
            "message": {"text": text},
        }
        with httpx.Client(timeout=15) as client:
            resp = client.post(url, params={"access_token": self.token}, json=payload)
            resp.raise_for_status()
            return resp.json()

    # ---------- Comments ----------
    def reply_to_comment(self, comment_id: str, message: str) -> dict:
        url = f"{self.base}/{comment_id}/comments"
        with httpx.Client(timeout=15) as client:
            resp = client.post(url, params={"access_token": self.token}, data={"message": message})
            resp.raise_for_status()
            return resp.json()

    def hide_comment(self, comment_id: str) -> dict:
        url = f"{self.base}/{comment_id}"
        with httpx.Client(timeout=15) as client:
            resp = client.post(url, params={"access_token": self.token}, data={"is_hidden": "true"})
            resp.raise_for_status()
            return resp.json()

    # ---------- Page subscription (ربط الصفحة بالـ Webhook) ----------
    def subscribe_page_to_webhook(self) -> dict:
        url = f"{self.base}/me/subscribed_apps"
        fields = "messages,messaging_postbacks,feed"
        with httpx.Client(timeout=15) as client:
            resp = client.post(url, params={"access_token": self.token, "subscribed_fields": fields})
            resp.raise_for_status()
            return resp.json()

    def get_page_info(self) -> dict:
        url = f"{self.base}/me"
        with httpx.Client(timeout=15) as client:
            resp = client.get(url, params={"access_token": self.token, "fields": "id,name"})
            resp.raise_for_status()
            return resp.json()


def verify_webhook_signature(app_secret: str, payload_body: bytes, signature_header: str | None) -> bool:
    """
    التحقق من أن طلب الـ webhook فعلاً قادم من Meta عبر التوقيع X-Hub-Signature-256.
    """
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected_sig = signature_header.split("sha256=")[-1]
    computed_sig = hmac.new(app_secret.encode(), payload_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected_sig, computed_sig)
