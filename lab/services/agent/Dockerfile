FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SECRETS_DIR=/secrets \
    STORY_PATH=/app/story/en.json \
    CACHE_DB=/data/cache.sqlite

# Versions match requirements-dev.txt (unit tests pass with these).
RUN pip install --no-cache-dir \
    fastapi==0.162.5 starlette==1.10.0 pydantic==2.14.3 uvicorn==0.54.0 httpx==0.28.1

WORKDIR /app
COPY services/agent/saasbot ./saasbot
COPY services/agent/static ./static
# Build context is lab/. The story is baked into the image; in development compose bind-mounts ./story over it.
COPY story/en.json ./story/en.json

EXPOSE 8080
CMD ["uvicorn", "saasbot.app:app", "--host", "0.0.0.0", "--port", "8080"]
