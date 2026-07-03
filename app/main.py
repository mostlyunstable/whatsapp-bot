import time
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status, Depends
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
import sentry_sdk
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from app.database.session import get_db_session
from fastapi.middleware.cors import CORSMiddleware
from app.config.settings import settings
from app.core.logging import setup_logging, logger, correlation_id_ctx
from app.core.exceptions import WhatsAppBotException
from app.api.v1.router import api_router

# Setup structured logging
setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup hook
    logger.info("Application starting up...", config={
                "env": settings.APP_ENV, "whatsapp_enabled": settings.is_whatsapp_enabled})

    # Initialize Sentry if DSN is provided
    if settings.SENTRY_DSN:
        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.APP_ENV,
            traces_sample_rate=1.0,
            profiles_sample_rate=1.0,
        )
        logger.info("Sentry monitoring initialized successfully")

    # Verify export directory is writable
    try:
        settings.export_dir.mkdir(parents=True, exist_ok=True)
        logger.info("Export directory validated", path=str(settings.export_dir.resolve()))
    except Exception as e:
        logger.error("Failed to create export directory", path=str(settings.export_dir), error=str(e))

    yield
    # Shutdown hook
    logger.info("Application shutting down...")
    from app.services.whatsapp_client import WhatsAppClient
    await WhatsAppClient.close_client()

app = FastAPI(
    title=settings.APP_NAME,
    description="Production-ready WhatsApp Business Bot Integration Service.",
    version="1.0.0",
    lifespan=lifespan
)


# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    """Intercept HTTP requests and set/propagate a unique trace correlation ID."""
    corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    token = correlation_id_ctx.set(corr_id)
    try:
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr_id
        return response
    finally:
        correlation_id_ctx.reset(token)


# Prometheus metrics definition
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests processed",
    ["method", "endpoint", "status"]
)
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"]
)


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    path = request.url.path
    # Ignore health, metrics, and api docs to avoid telemetry noise
    if path in ("/metrics", "/health", "/health/live", "/health/ready", "/docs", "/openapi.json"):
        return await call_next(request)

    method = request.method
    start_time = time.perf_counter()
    try:
        response = await call_next(request)
        status_code = response.status_code
        duration = time.perf_counter() - start_time
        HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=path, status=status_code).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(method=method, endpoint=path).observe(duration)
        return response
    except Exception:
        HTTP_REQUESTS_TOTAL.labels(method=method, endpoint=path, status=500).inc()
        raise


# Include API v1 router
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint checking application state and settings."""
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "whatsapp_integration_enabled": settings.is_whatsapp_enabled
    }


@app.get("/health/live", tags=["System"])
async def liveness_check():
    """Liveness probe to check if the server is running."""
    return {"status": "alive"}


@app.get("/health/ready", tags=["System"])
async def readiness_check(db: AsyncSession = Depends(get_db_session)):
    """Readiness probe to check if database connection is alive."""
    try:
        from sqlalchemy import text
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception as e:
        logger.error("Readiness check database connection failed", error=str(e))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not ready", "reason": "database connection failed"}
        )


@app.get("/metrics", tags=["System"])
def metrics():
    """Endpoint exposing Prometheus-compatible metrics for scraping."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.exception_handler(WhatsAppBotException)
async def whatsapp_bot_exception_handler(request: Request, exc: WhatsAppBotException):
    """Custom global error handler for domain exceptions."""
    logger.error("Domain exception caught", path=request.url.path, error=exc.message, status_code=exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message}
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Fallback handler for unhandled base system exceptions."""
    logger.exception("Unhandled application exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected server error occurred."}
    )
