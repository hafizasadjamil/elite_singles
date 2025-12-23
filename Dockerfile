# Multi-stage Dockerfile for EliteSingles Automation System
# Optimized for production deployment with anti-detection capabilities

FROM python:3.11-slim as base

# Install system dependencies
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    ca-certificates \
    fonts-liberation \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libwayland-client0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    xdg-utils \
    libu2f-udev \
    libvulkan1 \
    && rm -rf /var/lib/apt/lists/*

# Create app user
RUN useradd -m -u 1000 automation && \
    mkdir -p /app /logs /data && \
    chown -R automation:automation /app /logs /data

WORKDIR /app

# Install Python dependencies
FROM base as dependencies

# Copy requirements file
COPY requirements.txt .

# Install Python packages
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    playwright install chromium && \
    playwright install-deps chromium

# Production stage
FROM base as production

# Copy installed packages from dependencies stage
COPY --from=dependencies /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=dependencies /usr/local/bin /usr/local/bin
COPY --from=dependencies /root/.cache/ms-playwright /root/.cache/ms-playwright

# Copy application code
COPY --chown=automation:automation . /app/

# Set environment variables
ENV PYTHONPATH=/app/src \
    PYTHONUNBUFFERED=1 \
    LOG_LEVEL=INFO \
    LOG_DIR=/logs \
    USE_NST=false \
    DEV_MODE=false

# Expose ports
# 8001: Incoming WebSocket (Profile Data)
# 8002: Outgoing WebSocket (Consuming Apps) - Note: This is typically external
EXPOSE 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import requests; requests.get('http://localhost:8001/health', timeout=5)" || exit 1

# Switch to non-root user
USER automation

# Volume for logs and persistent data
VOLUME ["/logs", "/data"]

# Start the application
CMD ["python", "src/main.py"]
