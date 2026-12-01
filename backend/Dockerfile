# syntax=docker/dockerfile:1
# LaminixPCB backend: Django + gunicorn. Build from the repository root:
#   docker build -f backend/Dockerfile -t laminixpcb-backend .
FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first (cached unless requirements change)
# (Optional build secret "extra_ca": an extra CA certificate for builds behind a TLS-inspecting
#  proxy. Not needed normally; never stored in the image.)
COPY backend/requirements.txt backend/requirements.txt
RUN --mount=type=secret,id=extra_ca \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install -r backend/requirements.txt

# Our Gerber/Excellon parser package
COPY packages/pcbfab packages/pcbfab
RUN --mount=type=secret,id=extra_ca \
    if [ -f /run/secrets/extra_ca ]; then export PIP_CERT=/run/secrets/extra_ca; fi; \
    pip install ./packages/pcbfab

COPY shared shared
COPY backend backend

WORKDIR /app/backend
# Static files for the Django admin (served by whitenoise). A throwaway key is fine here.
RUN DJANGO_SECRET_KEY=build-only DJANGO_DEBUG=0 python manage.py collectstatic --noinput -v0

RUN useradd --system --uid 10001 --home /app laminix && chown -R laminix /app
USER laminix

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health/', timeout=4).status == 200 else 1)"

ENTRYPOINT ["/app/backend/docker-entrypoint.sh"]
CMD ["gunicorn", "drpcb.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "90", "--access-logfile", "-"]
