from pydantic import BaseModel


class ConnectFacebookPageRequest(BaseModel):
    page_id: str
    page_name: str
    page_access_token: str  # يُجلب من حوار OAuth في الفرونت إند (Facebook Login for Business)
    brand_context: str | None = None


class FacebookPageOut(BaseModel):
    id: str
    page_id: str
    page_name: str
    auto_reply_comments: bool
    auto_reply_messenger: bool
    webhook_subscribed: bool

    class Config:
        from_attributes = True
