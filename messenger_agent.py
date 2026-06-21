"""
AI Messenger Agent
يدير محادثة كاملة مع العميل عبر Messenger: يجاوب أسئلة، يعرض منتجات/أسعار،
ويستخدم Function Calling لتنفيذ أفعال حقيقية على قاعدة البيانات:
- create_lead: تسجيل عميل محتمل
- create_order: إنشاء طلب فعلي
- escalate_to_human: تحويل المحادثة لموظف بشري
"""
import json

from app.services.ai_engine import chat_completion

SYSTEM_PROMPT_TEMPLATE = """\
أنت موظف مبيعات وخدمة عملاء افتراضي يعمل نيابة عن البراند التالي. تتحدث بالعربية
بأسلوب ودود واحترافي، وتفهم اللهجة المصرية والعربية الفصحى.

معلومات البراند والمنتجات:
{brand_context}

تعليمات:
- جاوب على أسئلة العميل بدقة بناءً على معلومات البراند فقط، ولا تختلق معلومات غير موجودة.
- إذا أبدى العميل اهتماماً واضحاً بمنتج (لكن لم يؤكد الشراء بعد)، استخدم أداة create_lead.
- إذا أكّد العميل الشراء وأعطاك اسمه ورقم هاتفه والمنتج المطلوب، استخدم أداة create_order.
- إذا طلب العميل التحدث مع إنسان، أو كانت المشكلة معقدة جداً، استخدم أداة escalate_to_human.
- اطلب من العميل أي بيانات ناقصة (الاسم/الهاتف/العنوان) قبل تنفيذ create_order.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_lead",
            "description": "تسجيل عميل محتمل (Lead) عند إبداء اهتمام واضح دون تأكيد شراء بعد",
            "parameters": {
                "type": "object",
                "properties": {
                    "interest_product": {"type": "string"},
                    "estimated_value": {"type": "number"},
                    "lead_status": {"type": "string", "enum": ["hot", "warm", "cold"]},
                },
                "required": ["interest_product", "lead_status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_order",
            "description": "إنشاء طلب فعلي بعد تأكيد العميل للشراء وتوفر كل بياناته",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {"type": "string"},
                    "customer_phone": {"type": "string"},
                    "customer_address": {"type": "string"},
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "qty": {"type": "integer"},
                                "price": {"type": "number"},
                            },
                            "required": ["name", "qty", "price"],
                        },
                    },
                },
                "required": ["customer_name", "customer_phone", "items"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "description": "تحويل المحادثة لموظف بشري عند طلب العميل أو وجود مشكلة معقدة",
            "parameters": {
                "type": "object",
                "properties": {"reason": {"type": "string"}},
                "required": ["reason"],
            },
        },
    },
]


def run_messenger_agent(conversation_history: list[dict], brand_context: str) -> dict:
    """
    conversation_history: [{"role": "user"|"assistant", "content": "..."}]
    يُرجع: {"reply_text": str | None, "tool_calls": [{"name": str, "arguments": dict}]}
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_TEMPLATE.format(brand_context=brand_context)},
        *conversation_history,
    ]

    message = chat_completion(messages, tools=TOOLS, temperature=0.4)

    result = {"reply_text": message.content, "tool_calls": []}

    if message.tool_calls:
        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments)
            except json.JSONDecodeError:
                args = {}
            result["tool_calls"].append({"name": call.function.name, "arguments": args})

    return result
