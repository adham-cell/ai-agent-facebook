from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.database import get_db
from app.models import User, FacebookPage
from app.schemas.facebook import ConnectFacebookPageRequest, FacebookPageOut
from app.core.security import encrypt_token
from app.services.facebook_service import FacebookService

router = APIRouter(prefix="/facebook", tags=["Facebook"])


@router.post("/connect", response_model=FacebookPageOut)
def connect_page(
    payload: ConnectFacebookPageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "manager")),
):
    """
    ربط صفحة فيسبوك بالـ Tenant. الـ page_access_token يجب أن يكون Page Access Token
    (وليس User Access Token) ناتج عن Facebook Login for Business في الفرونت إند.
    """
    existing = db.query(FacebookPage).filter(FacebookPage.page_id == payload.page_id).first()
    if existing:
        raise HTTPException(status_code=400, detail="هذه الصفحة متصلة بالفعل بحساب آخر")

    page = FacebookPage(
        tenant_id=user.tenant_id,
        page_id=payload.page_id,
        page_name=payload.page_name,
        access_token_encrypted=encrypt_token(payload.page_access_token),
        brand_context=payload.brand_context,
    )
    db.add(page)
    db.flush()

    # اشتراك الصفحة فوراً في أحداث الـ Webhook (رسائل + تعليقات)
    fb = FacebookService(payload.page_access_token)
    try:
        fb.subscribe_page_to_webhook()
        page.webhook_subscribed = True
    except Exception:
        # نسمح بإتمام الربط حتى لو فشل الاشتراك التلقائي؛ يمكن إعادة المحاولة لاحقاً
        page.webhook_subscribed = False

    db.commit()
    db.refresh(page)
    return page


@router.get("/pages", response_model=list[FacebookPageOut])
def list_pages(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(FacebookPage).filter(FacebookPage.tenant_id == user.tenant_id).all()
