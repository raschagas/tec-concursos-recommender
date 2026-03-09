FROM python:3.12-slim

# Install Playwright system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
    libgbm1 libpango-1.0-0 libcairo2 libasound2 libatspi2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Claude CLI: mount from host via docker-compose volume
# The host must have claude CLI installed at ~/.local/bin/claude

WORKDIR /app

COPY pyproject.toml .
COPY src/ src/
COPY run.py .
RUN pip install --no-cache-dir "."

# Install Playwright browsers
RUN playwright install chromium

# Create non-root user and data directory
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser \
    && mkdir -p /data && chown appuser:appuser /data /app

USER appuser

ENV DATABASE_PATH=/data/tec.db
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

EXPOSE 8100

CMD ["python", "run.py"]
