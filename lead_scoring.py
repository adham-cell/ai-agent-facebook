"""
Lead Scoring بسيط: يحوّل lead_status القادم من الـ AI Agent إلى درجة رقمية،
قابل للتوسعة لاحقاً (تكرار التفاعل، قيمة الطلبات السابقة، سرعة الرد...).
"""
SCORE_MAP = {"hot": 85, "warm": 55, "cold": 20}


def score_for_status(status: str) -> int:
    return SCORE_MAP.get(status, 20)
