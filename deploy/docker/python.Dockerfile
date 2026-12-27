FROM python:3.14-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app

FROM base AS build
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
ARG SERVICE
COPY pyproject.toml uv.lock ./
COPY packages/py-common packages/py-common
COPY packages/py-domain packages/py-domain
COPY packages/py-testkit/pyproject.toml packages/py-testkit/pyproject.toml
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/agent/pyproject.toml apps/agent/pyproject.toml
COPY apps/chat/pyproject.toml apps/chat/pyproject.toml
COPY apps/sourcing/pyproject.toml apps/sourcing/pyproject.toml
COPY apps/identity/pyproject.toml apps/identity/pyproject.toml
COPY apps/${SERVICE} apps/${SERVICE}
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then export SSL_CERT_FILE=/run/secrets/extra_ca; fi \
    && uv sync --frozen --no-dev --no-editable --package niroo-${SERVICE} \
    && mkdir -p /app/migrations \
    && if [ -d apps/${SERVICE}/migrations ]; then cp -r apps/${SERVICE}/migrations apps/${SERVICE}/alembic.ini /app/; fi

FROM base AS runtime
LABEL org.opencontainers.image.source="https://github.com/resana-ai/niroo"
ARG SERVICE
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ "${SERVICE}" = "sourcing" ] && [ -s /run/secrets/extra_ca ]; then \
      cp /run/secrets/extra_ca /usr/local/share/ca-certificates/extra.crt && update-ca-certificates; \
    fi \
    && apt-get update \
    && apt-get upgrade -y \
    && if [ "${SERVICE}" = "sourcing" ]; then \
      apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 fontconfig fonts-dejavu-core shared-mime-info; \
    fi \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes --quiet pip \
    && groupadd --system --gid 10001 niroo \
    && useradd --system --uid 10001 --gid niroo --home-dir /app --no-create-home niroo
COPY --from=build --chown=niroo:niroo /app/.venv /app/.venv
COPY --from=build --chown=niroo:niroo /app/migrations /app/migrations
COPY --from=build --chown=niroo:niroo /app/alembic.in[i] /app/
ENV PATH="/app/.venv/bin:${PATH}" \
    XDG_CACHE_HOME=/tmp/cache \
    NIROO_SERVICE=${SERVICE}
USER 10001:10001
EXPOSE 8000 8002 8003 8004 8091
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=5 \
  CMD ["python", "-c", "import os,sys,urllib.request;p={'api':8000,'chat':8002,'agent':8003,'sourcing':8004,'identity':8091}[os.environ['NIROO_SERVICE']];sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{p}/livez',timeout=2).status==200 else 1)"]
CMD ["sh", "-c", "exec python -m niroo_${NIROO_SERVICE}"]
