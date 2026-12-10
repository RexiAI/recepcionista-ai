"""The tenant admin page (spec 005): login, settings, save, preview; never edits live config."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routers.admin import (
    auth_routes,
    preview,
    settings_routes,
    user_page_routes,
    users_routes,
)

router = APIRouter()
for _sub in (auth_routes, settings_routes, users_routes, user_page_routes, preview):
    router.include_router(_sub.router)
