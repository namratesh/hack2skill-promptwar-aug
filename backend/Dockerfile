# Project Aether — backend (FastAPI + LangChain/Groq)
FROM python:3.12-slim

WORKDIR /app

# Keep Python from writing .pyc files / buffering stdout — nicer container logs.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install deps first so this layer is cached across app-code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the actual application code (Agent 1 / Agent 2's app/ package).
COPY app ./app

EXPOSE 8000

# GET /api/health -> {"status": "ok"} (Agent 1's contract).
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health', timeout=2).status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
