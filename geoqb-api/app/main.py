"""
GeoQB API

A FastAPI application providing spatial knowledge graph services.
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
import math
import time

from app.config import get_settings
from app.database import init_db
from app.api.v1 import api_keys, auth, catalog, layer_assets, layers, query, workspaces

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


# Request timing middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add X-Process-Time header to all responses."""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


def _finite_or_text(value: float):
    """NaN and Infinity, which JSON lacks, as text: "nan", "inf", "-inf"."""
    return value if math.isfinite(value) else str(value)


# Exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        # Custom validators put the raised exception into the error context,
        # which the plain JSON encoder cannot serialize. Python's JSON reader
        # accepts NaN and Infinity, so the body and the errors can hold them.
        content=jsonable_encoder(
            {"detail": exc.errors(), "body": exc.body},
            custom_encoder={Exception: str, float: _finite_or_text},
        ),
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
