# Centrix in one image: the API, the calculators, PDF printing and the built web app.
#   docker compose up --build      then open http://localhost:8000

# 1. Build the web app.
FROM node:24-slim AS web
WORKDIR /src/web
RUN npm install --global pnpm@11.7.0
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY web/ ./
RUN pnpm build

# 2. The server.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.13 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev

# The plan is printed to PDF by a headless browser. Its installer needs libatomic.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && uv run --no-sync playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

COPY backend/ ./
COPY prompts/ /app/prompts/
# Tashkent map: places, population, offline tiles, fonts (see geo/SOURCES.md).
COPY geo/ /app/geo/
COPY --from=web /src/web/dist /app/web/dist

# The database and the cache of official statistics live here; mount a volume to keep them.
VOLUME /app/data
EXPOSE 8000
CMD ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
