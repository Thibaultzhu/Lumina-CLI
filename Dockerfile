FROM node:22.23.1-bookworm-slim AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit
COPY frontend/ ./
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.28-alpine AS web
COPY --chmod=755 deploy/runtime.sh /docker-entrypoint.d/45-runtime.sh
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=frontend /web/dist /usr/share/nginx/html

FROM python:3.12.13-slim-bookworm AS wheels
COPY backend/requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --disable-pip-version-check --timeout 120 --retries 5 --no-deps --only-binary=:all: --prefix=/install -r requirements.txt

FROM python:3.12.13-slim-bookworm AS mock
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates curl unzip libdigest-sha-perl && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 gateway
COPY --from=wheels /install /usr/local
WORKDIR /gateway
COPY backend ./backend
COPY fixtures ./fixtures
COPY scripts ./scripts
RUN mkdir -p /gateway/.local /opt/cli && chown gateway:gateway /gateway/.local /opt/cli
USER gateway
ENV PYTHONPATH=/gateway/backend PYTHONDONTWRITEBYTECODE=1 CLI_HOME=/opt/cli
ENTRYPOINT ["bash","scripts/container.sh"]

FROM mock AS lumina
RUN bash scripts/install-cli.sh && mkdir -p /opt/cli/.byteartist-cli/credentials
