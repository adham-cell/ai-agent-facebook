from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import User, Order, OrderStatus, Lead, Customer, Comment, Conversation

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tenant_id = user.tenant_id

    total_orders = db.query(func.count(Order.id)).filter(Order.tenant_id == tenant_id).scalar()
    total_sales = (
        db.query(func.coalesce(func.sum(Order.total_price), 0))
        .filter(Order.tenant_id == tenant_id, Order.status != OrderStatus.cancelled)
        .scalar()
    )
    total_customers = db.query(func.count(Customer.id)).filter(Customer.tenant_id == tenant_id).scalar()
    total_leads = db.query(func.count(Lead.id)).filter(Lead.tenant_id == tenant_id).scalar()
    hot_leads = (
        db.query(func.count(Lead.id))
        .filter(Lead.tenant_id == tenant_id, Lead.status == "hot")
        .scalar()
    )
    open_conversations = (
        db.query(func.count(Conversation.id))
        .filter(Conversation.tenant_id == tenant_id, Conversation.status == "open")
        .scalar()
    )
    pending_human_conversations = (
        db.query(func.count(Conversation.id))
        .filter(Conversation.tenant_id == tenant_id, Conversation.status == "handed_to_human")
        .scalar()
    )
    total_comments = db.query(func.count(Comment.id)).filter(Comment.tenant_id == tenant_id).scalar()

    conversion_rate = round((total_orders / total_leads) * 100, 1) if total_leads else 0.0

    return {
        "total_sales": float(total_sales),
        "total_orders": total_orders,
        "total_customers": total_customers,
        "total_leads": total_leads,
        "hot_leads": hot_leads,
        "conversion_rate_percent": conversion_rate,
        "open_conversations": open_conversations,
        "conversations_pending_human": pending_human_conversations,
        "total_comments_handled": total_comments,
    }
