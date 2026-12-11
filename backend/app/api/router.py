from fastapi import APIRouter

from app.api import approvals, auth, customers, dashboard, orders, products, users

api_router = APIRouter()
for module in (auth, users, customers, products, orders, approvals, dashboard):
    api_router.include_router(module.router)
