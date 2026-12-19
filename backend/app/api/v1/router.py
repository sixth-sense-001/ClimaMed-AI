"""Version 1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    catalog,
    health,
    insights,
    inventory_api,
    observations_api,
    simulation,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(catalog.router)
api_router.include_router(inventory_api.router)
api_router.include_router(observations_api.router)
api_router.include_router(simulation.router)
api_router.include_router(insights.router)
