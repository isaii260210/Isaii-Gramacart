"""Version 1 API router registry."""

from fastapi import APIRouter

from app.api.v1 import admin, auth, cart, catalog, geography, health, orders, payments, seller, users, warehouse

api_v1_router = APIRouter()
api_v1_router.include_router(health.router, tags=["System"])
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(geography.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(cart.router)
api_v1_router.include_router(orders.router)
api_v1_router.include_router(payments.router)
api_v1_router.include_router(seller.router)
api_v1_router.include_router(warehouse.router)
api_v1_router.include_router(admin.router)
