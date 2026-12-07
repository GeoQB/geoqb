# GeoQB demo image: the API, the MCP server and the demo scripts in one container.
#
# Build and start it with "docker compose up -d --build" in the repository root; see the
# "Mit Docker" section in demo/README.md. The layout under /opt/geoqb mirrors the
# repository, so the demo scripts run unchanged. demo/.data points at the volume /data,
# which holds the SQLite database, the API key and the signing secret.

FROM python:3.12-slim

RUN useradd --create-home --uid 1000 geoqb \
 && mkdir -p /data \
 && chown geoqb:geoqb /data

WORKDIR /opt/geoqb

# Dependencies first, so that code changes do not reinstall them. Every pinned
# package has a prebuilt wheel for Python 3.12 on amd64 and arm64, so no compiler
# is needed.
COPY geoqb-api/requirements.txt geoqb-api/requirements.txt
RUN python -m venv geoqb-api/.venv \
 && geoqb-api/.venv/bin/pip install --no-cache-dir --disable-pip-version-check -q \
      -r geoqb-api/requirements.txt

# The MCP server needs newer packages than the API, so it gets its own environment.
COPY geoqb-mcp geoqb-mcp
RUN python -m venv geoqb-mcp/.venv \
 && geoqb-mcp/.venv/bin/pip install --no-cache-dir --disable-pip-version-check -q ./geoqb-mcp

COPY geoqb-api/app geoqb-api/app
COPY demo demo
RUN ln -s /data demo/.data \
 && install -m 755 demo/docker/geoqb-demo /usr/local/bin/geoqb-demo

USER geoqb
ENV PYTHONUNBUFFERED=1
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
  CMD ["/opt/geoqb/geoqb-api/.venv/bin/python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('GEOQB_PORT', '8000'), timeout=4)"]

ENTRYPOINT ["geoqb-demo"]
CMD ["serve"]
