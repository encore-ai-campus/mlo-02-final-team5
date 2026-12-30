"""서비스 앱 생성."""

from collections.abc import Sequence
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy.orm import sessionmaker
from starlette.types import Lifespan

from common.db import create_db_engine
from common.errors import install_error_handlers
from common.health import router as health_router
from common.logging import configure_logging
from common.middleware import RequestContextMiddleware
from common.settings import ServiceSettings


def create_app(
    settings: ServiceSettings,
    *,
    routers: Sequence[APIRouter] = (),
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    configure_logging(settings.service_name, settings.log_level)
    engine = create_db_engine(settings)

    @asynccontextmanager
    async def app_lifespan(app: FastAPI):
        try:
            if lifespan is None:
                yield
            else:
                async with lifespan(app) as state:
                    yield state
        finally:
            if engine is not None:
                engine.dispose()

    show_docs = settings.environment != "prod"
    app = FastAPI(
        title=settings.service_name,
        lifespan=app_lifespan,
        docs_url="/docs" if show_docs else None,
        redoc_url="/redoc" if show_docs else None,
        openapi_url="/openapi.json" if show_docs else None,
    )
    app.state.settings = settings
    app.state.db_engine = engine
    app.state.session_factory = None if engine is None else sessionmaker(engine)

    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    for router in (health_router, *routers):
        app.include_router(router)
    return app
