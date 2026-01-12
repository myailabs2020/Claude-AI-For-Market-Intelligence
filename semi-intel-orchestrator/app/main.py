from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import structlog
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import setup_logging
from app.api.v1.router import api_router

from fastapi_limiter import FastAPILimiter
from redis import asyncio as aioredis
from app.core.config import settings

from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from app.core.telemetry import setup_telemetry
from app.db.session import engine


setup_telemetry("semi-intel-orchestrator")
# 1. Initialize Logging
setup_logging(json_logs=(settings.APP_ENV != "local"))
logger = structlog.get_logger()

# 2. Lifespan Events (Startup/Shutdown)
asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    redis = aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
    await FastAPILimiter.init(redis)
    logger.info("startup_complete", redis_status="connected")
    mcp_manager = MCPToolManager()
    await mcp_manager.initialize()
    # Inject into app state to share the singleton
    app.state.mcp_manager = mcp_manager

    yield
    # Shutdown
    await redis.close()
    await mcp_manager.shutdown()
    logger.info("shutdown")

app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

FastAPIInstrumentor.instrument_app(app)

SQLAlchemyInstrumentor().instrument(
    engine=engine.sync_engine 
)

# 3. Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("unhandled_exception", path=request.url.path, error=str(exc))
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error. Reference ID: logged_event"},
    )

app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health")
def health_check():
    # In production, check DB connection here
    return {"status": "healthy", "version": "1.0.0"}