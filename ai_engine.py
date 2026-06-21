"""
طبقة موحّدة للتعامل مع OpenAI API، تُستخدم من قِبل كل الـ AI Agents
(Comment Agent / Messenger Agent / لاحقاً: Content Engine، Analytics Engine...).

ملاحظة: اسم الموديل يُضبط عبر OPENAI_MODEL في .env بحيث يسهل تحديثه
لاحقاً دون تعديل الكود (راجع التوثيق الرسمي لـ Anthropic أو OpenAI لأحدث أسماء الموديلات).
"""
import json
from typing import Any

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings

_client = OpenAI(api_key=settings.OPENAI_API_KEY)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def chat_completion(
    messages: list[dict],
    tools: list[dict] | None = None,
    temperature: float = 0.4,
    response_format_json: bool = False,
) -> Any:
    """
    استدعاء موحّد لـ Chat Completions، مع إعادة محاولة تلقائية عند فشل الشبكة.
    إذا تم تمرير tools، تُعاد رسالة الـ response كاملة (قد تحتوي tool_calls).
    """
    kwargs: dict[str, Any] = {
        "model": settings.OPENAI_MODEL,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        kwargs["tools"] = tools
        kwargs["tool_choice"] = "auto"
    if response_format_json:
        kwargs["response_format"] = {"type": "json_object"}

    completion = _client.chat.completions.create(**kwargs)
    return completion.choices[0].message


def safe_json_loads(text: str, default: dict | None = None) -> dict:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return default or {}
