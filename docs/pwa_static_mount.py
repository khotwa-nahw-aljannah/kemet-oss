"""Attach the mobile API router and serve the PWA.

This module used to run `app.include_router(...)` and `app.mount(...)` at
import time against a name that did not exist, so importing app.main raised
NameError and the application could not start at all. It now exposes a
function the application calls once, after its own routers and health
endpoints are registered.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import router as mobile_api_router

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def mount_pwa(app: FastAPI) -> None:
    app.include_router(mobile_api_router)

    if WEB_DIR.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=str(WEB_DIR), html=True),
            name="pwa",
        )
