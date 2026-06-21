from fastapi import APIRouter

from app.api.routes import auth, facebook_connect, webhooks, leads, conversations, orders, dashboard

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(facebook_connect.router)
api_router.include_router(webhooks.router)
api_router.include_router(leads.router)
api_router.include_router(conversations.router)
api_router.include_router(orders.router)
api_router.include_router(dashboard.router)
