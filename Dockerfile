FROM python:3.12-slim

# Install Playwright system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
    libgbm1 libpango-1.0-0 libcairo2 libasound2 libatspi2.0-0 \
    curl && \
    rm -rf /var/lib/apt/lists/*

# Install Claude CLI
RUN curl -fsSL https://claude.ai/install.sh | sh || true

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir -e "."

# Install Playwright browsers
RUN playwright install chromium

COPY src/ src/
COPY run.py .

RUN mkdir -p /data

ENV DATABASE_PATH=/data/tec.db
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

EXPOSE 8100

CMD ["python", "run.py"]
