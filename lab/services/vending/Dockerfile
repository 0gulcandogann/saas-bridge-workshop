FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SECRETS_DIR=/secrets \
    STORY_PATH=/app/story/tr.json

# Sürümler requirements-dev.txt ile aynı (birim testleri bunlarla geçiyor).
RUN pip install --no-cache-dir \
    fastapi==0.162.5 starlette==1.10.0 pydantic==2.14.3 uvicorn==0.54.0

WORKDIR /app
COPY services/vending/bubbles ./bubbles
COPY services/vending/static ./static
# Build bağlamı lab/. Hikâye imaja gömülür; geliştirmede compose ./story'yi üstüne bağlar.
COPY story/tr.json ./story/tr.json

EXPOSE 8000
CMD ["uvicorn", "bubbles.app:app", "--host", "0.0.0.0", "--port", "8000"]
