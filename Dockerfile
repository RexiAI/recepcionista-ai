# CI passes --build-arg PYTHON_VERSION=$(cat .python-version); the default only serves local builds.
ARG PYTHON_VERSION=3.12
ARG MIN_PYTHON=3.11

FROM python:${PYTHON_VERSION}-slim AS build
ARG MIN_PYTHON
# Refuse an interpreter below the project floor (docs/adr/0002-python-311-floor.md).
RUN python -c "import sys; floor = tuple(map(int, '${MIN_PYTHON}'.split('.'))); \
sys.exit(0 if sys.version_info[:2] >= floor else 'Python ${MIN_PYTHON} or newer is required')"
RUN pip install --no-cache-dir uv==0.12.12
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
WORKDIR /src
COPY pyproject.toml uv.lock README.md ./
COPY app ./app
RUN uv sync --frozen --no-dev --no-editable

FROM python:${PYTHON_VERSION}-slim AS final
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /data/tenants /data/db /app/config/tenants \
    && chown -R app:app /data
COPY --from=build /opt/venv /opt/venv
COPY config/tenants/example.yml /app/config/tenants/example.yml
ENV PATH="/opt/venv/bin:${PATH}" \
    RECEPTIONIST_TENANTS_DIR=/data/tenants \
    RECEPTIONIST_DATABASE_URL=sqlite:////data/db/app.db
WORKDIR /app
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
