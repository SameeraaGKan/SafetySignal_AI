from fastapi import APIRouter

from app.api.v1 import auth, export, followups, health, intake, reports, reviewer

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(intake.router)
api_router.include_router(reports.router)
api_router.include_router(reviewer.router)
api_router.include_router(followups.router)
api_router.include_router(export.router)
