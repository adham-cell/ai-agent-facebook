from datetime import datetime
from pydantic import BaseModel


class LeadOut(BaseModel):
    id: str
    customer_id: str
    status: str
    score: int
    interest_product: str | None
    estimated_value: float | None
    created_at: datetime

    class Config:
        from_attributes = True


class MessageOut(BaseModel):
    sender: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationOut(BaseModel):
    id: str
    customer_id: str
    channel: str
    status: str
    created_at: datetime
    messages: list[MessageOut] = []

    class Config:
        from_attributes = True
