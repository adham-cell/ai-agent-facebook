"""
AI Comment Agent
يستقبل تعليق فيسبوك، يصنّفه (سؤال/شكوى/مدح/سبام/نية شراء)، ثم يقرر:
- الرد تلقائياً
- إخفاء التعليق (سبام/إساءة)
- تحويله لإنسان (شكوى حساسة)
- إنشاء Lead (نية شراء واضحة)
"""
from app.services.ai_engine import chat_completion, safe_json_loads

CLASSIFY_SYSTEM_PROMPT = """\
أنت مساعد ذكاء اصطناعي متخصص في تحليل تعليقات السوشيال ميديا لصفحات تجارية عربية
(تفهم العربية الفصحى واللهجة المصرية والإنجليزية).

مهمتك: تحليل التعليق وإرجاع JSON فقط بهذا الشكل بالضبط، بدون أي نص إضافي:
{
  "classification": "question | complaint | praise | purchase_intent | spam | other",
  "sentiment": "positive | neutral | negative",
  "should_hide": true/false,
  "should_escalate_to_human": true/false,
  "suggested_reply": "نص الرد المقترح بالعربية، بأسلوب الـ brand_voice المعطى"
}

قواعد:
- spam أو إساءة أو ألفاظ بذيئة => should_hide: true
- شكوى حادة أو تتعلق بمشكلة كبيرة (مثل: منتج تالف، عدم استلام الطلب منذ مدة طويلة) => should_escalate_to_human: true
- لا تكتب suggested_reply لو should_hide=true
"""


def classify_and_draft_reply(comment_text: str, brand_context: str) -> dict:
    messages = [
        {"role": "system", "content": CLASSIFY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"سياق البراند:\n{brand_context}\n\n"
                f"نص التعليق:\n{comment_text}"
            ),
        },
    ]
    message = chat_completion(messages, response_format_json=True, temperature=0.3)
    return safe_json_loads(
        message.content,
        default={
            "classification": "other",
            "sentiment": "neutral",
            "should_hide": False,
            "should_escalate_to_human": True,
            "suggested_reply": "",
        },
    )
