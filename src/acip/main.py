"""FastAPI application factory and composition root entry point."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from acip.config.settings import Settings
from acip.container import Container, create_container
from acip.modules.analytics.presentation.api.v1.analytics import router as analytics_router
from acip.modules.analytics.presentation.api.v1.cdr_analytics import router as cdr_analytics_router
from acip.modules.copilot.presentation.api.v1.copilot import router as copilot_router
from acip.modules.graph.presentation.api.v1.graph import router as graph_router
from acip.modules.intelligence.presentation.api.v1.intelligence import router as intelligence_router
from acip.modules.communication.presentation.api.v1.cdr import router as cdr_router
from acip.modules.communication.presentation.api.v1.phones import router as phones_router
from acip.modules.communication.presentation.api.v1.sms import router as sms_router
from acip.modules.etl.presentation.api.v1.imports import router as imports_router
from acip.modules.identity.presentation.api.v1.auth import router as auth_router
from acip.modules.investigation.presentation.api.v1.investigation import router as investigation_router
from acip.modules.reports.presentation.api.v1.reports import router as reports_router
from acip.presentation.api.v1.health import router as health_router
from acip.presentation.api.v1.monitoring import router as monitoring_router
from acip.presentation.middleware.request_logging import RequestLoggingMiddleware
from acip.presentation.responses import ApiErrorResponse, ErrorDetail
from acip.shared_kernel.domain.exceptions import AcipError, AuthenticationError, AuthorizationError, NotFoundError
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    app_settings = settings or Settings()  # type: ignore[call-arg]
    app_container = container or create_container()
    app_container.config.override(app_settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        app_container.init_resources()
        logger.info("application_started", app_name=app_settings.app_name, env=app_settings.app_env)
        yield
        logger.info("application_stopped")

    app = FastAPI(
        title=app_settings.app_name,
        description="Enterprise AI Communication Intelligence Platform",
        version="0.1.0",
        docs_url=f"/api/{app_settings.api_version}/docs" if not app_settings.is_production else None,
        openapi_url=f"/api/{app_settings.api_version}/openapi.json"
        if not app_settings.is_production
        else None,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if app_settings.request_logging_enabled:
        app.add_middleware(RequestLoggingMiddleware)

    app.include_router(health_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(monitoring_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(auth_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(imports_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(cdr_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(sms_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(phones_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(investigation_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(analytics_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(cdr_analytics_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(intelligence_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(graph_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(copilot_router, prefix=f"/api/{app_settings.api_version}")
    app.include_router(reports_router, prefix=f"/api/{app_settings.api_version}")

    api_prefix = f"/api/{app_settings.api_version}"

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        """Redirect bare host visits to API docs or health."""
        target = f"{api_prefix}/docs" if not app_settings.is_production else f"{api_prefix}/health"
        return RedirectResponse(url=target, status_code=307)

    @app.get("/docs", include_in_schema=False)
    async def docs_redirect() -> RedirectResponse:
        return RedirectResponse(url=f"{api_prefix}/docs", status_code=307)

    @app.exception_handler(AuthenticationError)
    async def authentication_error_handler(_request: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content=ApiErrorResponse(
                error=ErrorDetail(code=exc.code, message=exc.message),
            ).model_dump(),
        )

    @app.exception_handler(AuthorizationError)
    async def authorization_error_handler(_request: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(
            status_code=403,
            content=ApiErrorResponse(
                error=ErrorDetail(code=exc.code, message=exc.message),
            ).model_dump(),
        )

    @app.exception_handler(NotFoundError)
    async def not_found_error_handler(_request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ApiErrorResponse(
                error=ErrorDetail(code=exc.code, message=exc.message),
            ).model_dump(),
        )

    @app.exception_handler(AcipError)
    async def acip_error_handler(_request: Request, exc: AcipError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=ApiErrorResponse(
                error=ErrorDetail(code=exc.code, message=exc.message),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception", error=str(exc))
        return JSONResponse(
            status_code=500,
            content=ApiErrorResponse(
                error=ErrorDetail(
                    code="INTERNAL_ERROR",
                    message="An unexpected error occurred",
                ),
            ).model_dump(),
        )

    app.state.container = app_container
    return app


app = create_app()
