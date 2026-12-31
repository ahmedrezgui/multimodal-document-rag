FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 \
    DI_ENVIRONMENT=production DI_STORAGE_DIR=/var/lib/folio PATH="/app/.venv/bin:$PATH"
RUN python -m pip install --no-cache-dir uv==0.14.0 \
    && useradd -r -u 10001 -m folio \
    && install -d -m 0700 -o folio /var/lib/folio
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY src ./src
RUN uv sync --locked --no-dev --no-editable --no-cache
USER folio
EXPOSE 8000
CMD ["uvicorn","document_intelligence.api:create_app","--factory","--no-access-log","--host","0.0.0.0"]
