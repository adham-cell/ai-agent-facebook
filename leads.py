from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database import get_db
from app.models import User, Lead
from app.schemas.crm import LeadOut

router = APIRouter(prefix="/leads", tags=["CRM - Leads"])


@router.get("", response_model=list[LeadOut])
def list_leads(
    status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Lead).filter(Lead.tenant_id == user.tenant_id)
    if status:
        query = query.filter(Lead.status == status)
    return query.order_by(Lead.score.desc()).all()
