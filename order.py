from datetime import datetime
from pydantic import BaseModel


class OrderOut(BaseModel):
    id: str
    order_number: str
    items: list[dict]
    total_price: float
    customer_name: str
    customer_phone: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class UpdateOrderStatusRequest(BaseModel):
    status: str
