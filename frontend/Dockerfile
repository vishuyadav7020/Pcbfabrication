# syntax=docker/dockerfile:1
# LaminixPCB website: React build served by nginx, which also routes /api to Django and
# /<bucket>/ to object storage. Build from the repository root:
#   docker build -f frontend/Dockerfile --build-arg VITE_SITE_URL=https://laminixpcb.in -t laminixpcb-web .
FROM node:22-alpine AS build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
# (Optional build secret "extra_ca", see backend/Dockerfile.)
RUN --mount=type=secret,id=extra_ca \
    if [ -f /run/secrets/extra_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/extra_ca; fi; \
    npm ci --no-audit --no-fund
COPY shared /app/shared
COPY frontend ./
ARG VITE_SITE_URL=http://localhost
ENV VITE_SITE_URL=${VITE_SITE_URL}
RUN npm run build

FROM nginx:1.27-alpine
COPY deploy/nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY deploy/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY --from=build /app/frontend/build/client /usr/share/nginx/html
ENV S3_BUCKET=drpcb-uploads \
    BACKEND_UPSTREAM=backend:8000 \
    S3_UPSTREAM=s3:8333
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1/healthz || exit 1
