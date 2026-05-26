# =============================================================================
# AIS-RTS Backend Dockerfile
# Multi-stage build: builder + runtime for minimal image size
# =============================================================================

FROM python:3.12-slim AS builder

WORKDIR /app

# Install build dependencies
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Copy package configs first (layer caching)
COPY pyproject.toml setup.cfg setup.py ./

# Install AIS-RTS with all optional dependencies into a wheel cache
RUN pip install --no-cache-dir -e ".[all]" || \
    pip install --no-cache-dir -e ".[graph,mcp,hooks]"

# ── Runtime stage ───────────────────────────────────────────────────────────

FROM python:3.12-slim AS runtime

LABEL org.opencontainers.image.title="AIS-RTS Backend"
LABEL org.opencontainers.image.description="AI Scope Relationship Tracking System"
LABEL org.opencontainers.image.source="https://github.com/4waymedia/ais-rts"

# Install runtime dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      git \
      curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application source
COPY pyproject.toml setup.cfg setup.py ./
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY hooks/ ./hooks/
COPY data/ ./data/
COPY tests/ ./tests/

# Create data directories
RUN mkdir -p /app/data/extracted /app/data/semantic /app/data/derived \
             /app/data/graph /app/data/scope /app/data/tracking \
             /app/data/validation

# Install the package in editable mode
RUN pip install --no-cache-dir -e ".[all]" 2>/dev/null || \
    pip install --no-cache-dir -e ".[graph,mcp,hooks]" 2>/dev/null || \
    pip install --no-cache-dir -e ".[graph]"

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Default: run the MCP server (overridable via docker-compose)
CMD ["python", "-m", "src.mcp.ais_rts_server"]