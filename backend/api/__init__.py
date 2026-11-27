"""API routers package — import all routers here for clean mounting in main.py."""
from api import auth_router, dashboard_router, integrations_router, meetings_router, settings_router, tasks_router

__all__ = [
    "auth_router",
    "dashboard_router",
    "integrations_router",
    "meetings_router",
    "settings_router",
    "tasks_router",
]
