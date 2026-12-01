from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.customers.models  # noqa: F401  (registers tables)
from app import health
from app.config import get_settings
from app.customers.router import router as customers_router
from app.errors import register_exception_handlers


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title="Customer API", version="1.0.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Content-Type"],
    )
    register_exception_handlers(application)
    application.include_router(health.router)
    application.include_router(customers_router)
    return application


app = create_app()
