# Multi-stage build for production-ready GeoQB API

# Stage 1: Builder
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Build wheels for the requirements and everything they depend on, including the
# extras such as pydantic[email]. With --no-deps the extras were lost and the API
# stopped at import ("email-validator is not installed").
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /build/wheels -r requirements.txt

# Stage 2: Runtime
FROM python:3.12-slim

# Create non-root user
RUN groupadd -r geoqb -g 1000 && \
    useradd -r -g geoqb -u 1000 -m -s /sbin/nologin geoqb

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install the requirements, extras included, from the wheels of the builder only
COPY requirements.txt /tmp/requirements.txt
COPY --from=builder /build/wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r /tmp/requirements.txt \
    && rm -rf /wheels /tmp/requirements.txt

# Copy application code
COPY app/ /app/app/

# Change ownership to non-root user
RUN chown -R geoqb:geoqb /app

# Switch to non-root user
USER geoqb

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
