"""FastAPI entry point: builds the app and mounts the routers. Interactive docs: /docs"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError

from config import settings
from errors import handle_integrity_error
from routers import (
    audit,
    auth,
    calendar,
    constraints,
    equipments,
    groups,
    health,
    notes,
    notifications,
    periods,
    programs,
    roles,
    rooms,
    schedules,
    sessions,
    slots,
    users,
    volumes,
)

app = FastAPI(title="SAE EDT - Groupe 3")

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(IntegrityError, handle_integrity_error)

for module in (
    health,
    auth,
    users,
    roles,
    periods,
    programs,
    volumes,
    groups,
    rooms,
    equipments,
    constraints,
    sessions,
    slots,
    notes,
    schedules,
    calendar,
    notifications,
    audit,
):
    app.include_router(module.router)
