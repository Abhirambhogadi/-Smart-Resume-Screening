# Stage 1: Build React + Vite production frontend
FROM node:22-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python + FastAPI + ML/NLP runtime
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    NLTK_DATA=/usr/local/share/nltk_data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && python -c "import nltk; [nltk.download(p, download_dir='/usr/local/share/nltk_data', quiet=True) for p in ('punkt','punkt_tab','stopwords','wordnet','omw-1.4')]"

COPY . .
COPY --from=frontend-builder /frontend/dist ./frontend/dist

RUN mkdir -p uploads outputs data/app_state \
    && python scripts/generate_samples.py

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
