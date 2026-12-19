# One image, one service: web + worker in the same process.
# Works on Railway, Fly.io, Render, Koyeb or any Docker host.
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    KEMET_EMBED_WORKER=true
WORKDIR /srv
# libraqm gives Pillow its Arabic shaping for the study-table image (optional).
RUN apt-get update \
 && apt-get install -y --no-install-recommends libraqm0 ffmpeg tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-optional.txt ./
RUN pip install -r requirements.txt \
 && (pip install -r requirements-optional.txt || echo "optional extras skipped")
COPY . .
# Single process on purpose: the embedded worker must run exactly once.
CMD ["sh", "-c", "python -m scripts.apply_migrations && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
