FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
WORKDIR /build
COPY requirements.lock.txt .
RUN python -m pip install --no-cache-dir --prefix=/install -r requirements.lock.txt

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN useradd --uid 10001 --create-home app
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/__init__.py ./services/__init__.py
COPY services/orchestrator ./services/orchestrator
COPY services/critic ./services/critic
COPY services/tool_layer/sanitize.py ./services/tool_layer/sanitize.py
COPY services/ideation ./services/ideation
COPY services/validation ./services/validation
COPY services/scorer/provider.py ./services/scorer/provider.py
COPY services/scorer/ollama.py ./services/scorer/ollama.py
COPY shared ./shared
COPY config/model-qwen-base.json ./config/model-qwen-base.json
COPY config/model-qwen-step6c-trial.json ./config/model-qwen-step6c-trial.json
COPY config/model-qwen-step6c-final.json ./config/model-qwen-step6c-final.json
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["python", "-m", "uvicorn", "services.orchestrator.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
