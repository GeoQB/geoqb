"""Application configuration management."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "GeoQB API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # API
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 10

    # Redis
    REDIS_URL: str
    REDIS_CACHE_TTL: int = 3600

    # Email
    SENDGRID_API_KEY: str = ""
    FROM_EMAIL: str = "noreply@geoqb.io"
    SUPPORT_EMAIL: str = "support@geoqb.io"

    # TigerGraph
    TIGERGRAPH_HOST: str
    TIGERGRAPH_USERNAME: str
    TIGERGRAPH_PASSWORD: str
    TIGERGRAPH_GRAPHNAME: str = "GeoQB"

    # OpenStreetMap data source
    # Public Overpass servers, tried in this order until one answers
    OVERPASS_URLS: List[str] = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ]
    OVERPASS_TIMEOUT_SECONDS: int = 90
    OVERPASS_ATTEMPTS: int = 3
    OVERPASS_RETRY_WAIT_SECONDS: float = 10
    OVERPASS_CACHE_TTL_HOURS: int = 24

    # ER1 (onboarding.guide / aims-core) data source for the Markt-Erkundung connector.
    # ER1_API_KEY is a secret: it is sent only as a Bearer header, never stored in a
    # layer's source_config and never returned in a response. Point ER1_API_URL at a
    # local instance (e.g. http://localhost:8081) for development.
    ER1_API_URL: str = "https://onboarding.guide"
    ER1_API_KEY: str = ""
    ER1_TIMEOUT_SECONDS: int = 30
    ER1_PAGE_SIZE: int = 200
    ER1_MAX_ITEMS: int = 5000
    # A hard cap on pages fetched per build, so a small area over a large context (or a
    # server that never signals the last page) cannot page without end.
    ER1_MAX_PAGES: int = 50

    # Largest area a workspace or layer may cover
    MAX_RADIUS_KM: float = 25.0
    # Data is loaded this far beyond a workspace area, so that scores near the
    # edge are not too low for lack of neighbors
    AREA_BUFFER_KM: float = 2.0

    # Stripe
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""

    # Frontend
    FRONTEND_URL: str = "http://localhost:3000"

    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # Usage Limits
    FREE_PLAN_LAYER_LIMIT: int = 5
    FREE_PLAN_QUERY_LIMIT: int = 100
    PROFESSIONAL_PLAN_LAYER_LIMIT: int = 50
    PROFESSIONAL_PLAN_QUERY_LIMIT: int = 10000
    BUSINESS_PLAN_LAYER_LIMIT: int = 200
    BUSINESS_PLAN_QUERY_LIMIT: int = 100000

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
