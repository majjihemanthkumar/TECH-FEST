"""
POLYTECHFEST 2026–27 — ADMINISTRATION VIEW ROUTER AGGREGATOR
Aggregates administration view routers into a single master router.
"""
from fastapi import APIRouter
from app.views.administration.super_admin import router as super_admin_router

router = APIRouter()
router.include_router(super_admin_router)
