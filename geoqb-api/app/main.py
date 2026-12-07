"""
GeoQB API

A FastAPI application providing spatial knowledge graph services.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.datastructures import MutableHeaders
import time

from app.config import get_settings
from app.database import init_db
from app.api.v1 import (
    api_keys,
    auth,
    catalog,
    examples,
    layer_assets,
    layers,
    query,
    workspaces,
)

settings = get_settings()

# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Layer stacks for questions about places, built from OpenStreetMap.",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ProcessTimeMiddleware:
    """
    Add the X-Process-Time header: seconds until the answer starts.

    A plain ASGI middleware on purpose. Starlette's BaseHTTPMiddleware, which
    @app.middleware("http") uses, finishes an answer only after the request's
    background tasks, such as layer builds: a client that sends its next
    request over the same connection would wait until they are done.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        start_time = time.time()

        async def send_with_time(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.append("X-Process-Time", str(time.time() - start_time))
            await send(message)

        await self.app(scope, receive, send_with_time)


app.add_middleware(ProcessTimeMiddleware)


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    Handle validation errors.

    Each error names its field, type and message. The answer does not repeat the
    request or the refused value, which can be a password; nor the error context,
    which can hold an exception the JSON encoder cannot write.
    """
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": [
                {"type": error["type"], "loc": list(error["loc"]), "msg": error["msg"]}
                for error in exc.errors()
            ]
        },
    )


@app.exception_handler(SQLAlchemyError)
async def database_exception_handler(request: Request, exc: SQLAlchemyError):
    """Handle database errors."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Database error occurred"},
    )


# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup."""
    init_db()
    print(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} started")
    print(f"📊 Environment: {settings.ENVIRONMENT}")
    if settings.DEBUG:
        print("🔗 API docs: /docs")
    else:
        print("🔗 API schema: /openapi.json (interactive docs need DEBUG=true)")


# Health check endpoints
@app.get("/health", tags=["health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["root"])
async def root():
    """Root endpoint."""
    return {
        "message": "Welcome to GeoQB API",
        "version": settings.APP_VERSION,
        "docs": "/docs" if settings.DEBUG else "Interactive docs are off (DEBUG=false)",
        "openapi": "/openapi.json",
    }


# Include routers
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(workspaces.router, prefix=settings.API_V1_PREFIX)
app.include_router(layers.router, prefix=f"{settings.API_V1_PREFIX}/workspaces")
app.include_router(query.router, prefix=f"{settings.API_V1_PREFIX}/workspaces")
app.include_router(api_keys.router, prefix=settings.API_V1_PREFIX)
app.include_router(catalog.router, prefix=settings.API_V1_PREFIX)
app.include_router(layer_assets.router, prefix=settings.API_V1_PREFIX)
app.include_router(examples.router, prefix=settings.API_V1_PREFIX)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
