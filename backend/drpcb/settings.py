"""Django settings for the LaminixPCB backend.

Everything environment-specific comes from environment variables (see
../.env.example). Defaults are safe for local development only.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

env = environ.Env()
environ.Env.read_env(REPO_ROOT / ".env", overwrite=False)

DEBUG = env.bool("DJANGO_DEBUG", default=False)
SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-insecure-change-me" if DEBUG else environ.Env.NOTSET)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=["http://localhost:5173"])

INSTALLED_APPS = [
    "drpcb.apps.MongoAdminConfig",
    "drpcb.apps.MongoAuthConfig",
    "drpcb.apps.MongoContentTypesConfig",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_mongodb_backend",
    "rest_framework",
    "apps.accounts",
    "apps.catalog",
    "apps.contact",
    "apps.quotes",
    "apps.orders",
    "apps.staff",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves /django-static/ (Django admin CSS/JS)
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "drpcb.urls"
WSGI_APPLICATION = "drpcb.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database: MongoDB via the official django-mongodb-backend -------------
DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": env("MONGODB_URI", default="mongodb://localhost:27017/?replicaSet=rs0&directConnection=true"),
        "NAME": env("MONGODB_DB", default="drpcb"),
    },
}
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"
MIGRATION_MODULES = {
    "admin": "mongo_migrations.admin",
    "auth": "mongo_migrations.auth",
    "contenttypes": "mongo_migrations.contenttypes",
}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

# --- Cache (rate limiting). Redis in production, local memory in dev -------
REDIS_URL = env("REDIS_URL", default="")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Sessions live in MongoDB (survive restarts); with Redis they are also cached for speed.
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db" if REDIS_URL else "django.contrib.sessions.backends.db"
# Secure (HTTPS-only) cookies. Turn off only for plain-http testing on a local network.
SECURE_COOKIES = env.bool("SECURE_COOKIES", default=not DEBUG)
SESSION_COOKIE_SECURE = SECURE_COOKIES
CSRF_COOKIE_SECURE = SECURE_COOKIES
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)  # set e.g. 31536000 once HTTPS is permanent
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "contact": env("THROTTLE_CONTACT", default="5/hour"),
        "upload": env("THROTTLE_UPLOAD", default="20/hour"),
        "quote": env("THROTTLE_QUOTE", default="120/hour"),
        "otp": env("THROTTLE_OTP", default="5/10min"),  # code requests (emails sent)
        "otp_verify": env("THROTTLE_OTP_VERIFY", default="20/10min"),  # code checks; each code also allows 5 tries
    },
    "EXCEPTION_HANDLER": "drpcb.errors.friendly_exception_handler",
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

# --- Email (Django 6.1 MAILERS) ---------------------------------------------
# Console output in development; set EMAIL_HOST etc. for real SMTP (Resend,
# Zoho, Gmail...).
EMAIL_HOST = env("EMAIL_HOST", default="")
if EMAIL_HOST:
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": EMAIL_HOST,
                "port": env.int("EMAIL_PORT", default=587),
                "username": env("EMAIL_HOST_USER", default=""),
                "password": env("EMAIL_HOST_PASSWORD", default=""),
                "use_tls": env.bool("EMAIL_USE_TLS", default=True),
                "timeout": env.int("EMAIL_TIMEOUT", default=15),  # never hang a request on a slow mail server
            },
        }
    }
else:
    MAILERS = {"default": {"BACKEND": "django.core.mail.backends.console.EmailBackend"}}
del EMAIL_HOST
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="LaminixPCB <no-reply@laminixpcb.example>")
ADMIN_NOTIFY_EMAIL = env("ADMIN_NOTIFY_EMAIL", default="vishu21csu370@gmail.com")

# --- Uploads & quotes -------------------------------------------------------
UPLOAD_MAX_BYTES = env.int("UPLOAD_MAX_MB", default=25) * 1024 * 1024
UPLOAD_MODEL_MAX_BYTES = env.int("UPLOAD_MODEL_MAX_MB", default=60) * 1024 * 1024  # STL/OBJ for 3D printing
QUOTE_VALID_DAYS = env.int("QUOTE_VALID_DAYS", default=7)
# Until Razorpay is integrated every customer may choose "bank transfer / pay later".
# Set to False once online payment is live: then only approved business customers can.
PAY_LATER_FOR_ALL = env.bool("PAY_LATER_FOR_ALL", default=True)
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=60 * 60 * 24 * 30)
DOWNLOAD_URL_SECONDS = env.int("DOWNLOAD_URL_SECONDS", default=300)
UPLOAD_STORAGE = {
    "BACKEND": env("UPLOAD_STORAGE_BACKEND", default="s3"),  # "s3" or "memory" (tests)
    "ENDPOINT_URL": env("S3_ENDPOINT_URL", default="http://127.0.0.1:8333"),
    "PUBLIC_URL": env("S3_PUBLIC_URL", default="http://localhost:5173"),
    "BUCKET": env("S3_BUCKET", default="drpcb-uploads"),
    "ACCESS_KEY": env("S3_ACCESS_KEY", default="drpcb-dev-access"),
    "SECRET_KEY": env("S3_SECRET_KEY", default="drpcb-dev-secret-key"),
    "REGION": env("S3_REGION", default="us-east-1"),
}

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/django-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
