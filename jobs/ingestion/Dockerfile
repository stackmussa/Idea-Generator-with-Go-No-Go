FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
WORKDIR /build
COPY requirements.lock.txt .
RUN python -m pip install --no-cache-dir --prefix=/install -r requirements.lock.txt

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN useradd --uid 10001 --create-home app
WORKDIR /app
COPY --from=build /install /usr/local
COPY services/__init__.py ./services/__init__.py
COPY services/knowledge_base ./services/knowledge_base
COPY shared ./shared
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY jobs ./jobs
USER app
EXPOSE 8000
HEALTHCHECK NONE
ENTRYPOINT ["python", "-m", "jobs.ingestion.run"]
