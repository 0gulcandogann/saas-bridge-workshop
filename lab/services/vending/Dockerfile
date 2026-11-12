FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SECRETS_DIR=/secrets \
    STORY_PATH=/app/story/tr.json

# Sürümler requirements-dev.txt ile aynı (birim testleri bunlarla geçiyor).
RUN pip install --no-cache-dir \
    fastapi==0.162.5 starlette==1.10.0 pydantic==2.14.3 uvicorn==0.54.0

WORKDIR /app
COPY bubbles ./bubbles
COPY static ./static
# tr.json bu build bağlamının dışında (lab/story); compose ile /app/story'ye bağlanır.

EXPOSE 8000
CMD ["uvicorn", "bubbles.app:app", "--host", "0.0.0.0", "--port", "8000"]
