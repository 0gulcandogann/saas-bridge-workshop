# NextBridge ticket office (payment webhook + ticket state).
FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SECRETS_DIR=/secrets \
    STORY_PATH=/app/story/en.json

WORKDIR /app
# Build context is lab/. Dependencies first, so code changes do not reinstall them.
COPY services/tickets/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY services/tickets/boxoffice ./boxoffice
# Build context is lab/. The story is baked into the image; in development compose bind-mounts ./story over it.
COPY story/en.json ./story/en.json

EXPOSE 8000
CMD ["uvicorn", "boxoffice.app:app", "--host", "0.0.0.0", "--port", "8000"]
