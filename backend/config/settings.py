"""
Django settings for the Billing, Inventory & Dues system.

Database: SQLite by default (local dev). To move to PostgreSQL later, just set
DATABASE_URL, e.g.  DATABASE_URL=postgres://user:pass@host:5432/dbname
No code change is needed (standard ORM only).
"""
import os
from datetime import timedelta
from pathlib import Path
import sys

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Neon init writes DATABASE_URL and Neon metadata to the repository-root .env.local.
# Keep laptop-only local settings in backend/.env, with Neon values taking precedence.
load_dotenv(BASE_DIR.parent / ".env.local")
load_dotenv(BASE_DIR / ".env")

NEON_DATABASE_URL = os.environ.pop("DATABASE_URL", "")
DEPLOYMENT_MODE = os.environ.get("DEPLOYMENT_MODE", "local").lower()

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me-before-going-live-0123456789")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
if not DEBUG:
    ALLOWED_HOSTS.append(".onrender.com")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.accounts",
    "apps.inventory",
    "apps.billing",
    "apps.reports",
    "apps.sync",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

WSGI_APPLICATION = "config.wsgi.application"

IS_TEST_RUN = "test" in sys.argv

DATABASES = {
    "default": dj_database_url.config(
        default=(
            f"sqlite:///{BASE_DIR / 'test.sqlite3'}"
            if IS_TEST_RUN
            else (
                NEON_DATABASE_URL
                if DEPLOYMENT_MODE == "cloud" and NEON_DATABASE_URL
                else os.environ.get("APP_DATABASE_URL", f"sqlite:///{BASE_DIR / 'db.sqlite3'}")
            )
        ),
        conn_max_age=600,
        conn_health_checks=True,
    )
}

if DATABASES["default"].get("ENGINE") == "django.db.backends.postgresql":
    DATABASES["default"].setdefault("OPTIONS", {})["connect_timeout"] = 10

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- REST framework / JWT -------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ("rest_framework_simplejwt.authentication.JWTAuthentication",),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "apps.accounts.pagination.FlexiblePagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min"},
    "EXCEPTION_HANDLER": "apps.accounts.exceptions.friendly_exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---- Security knobs -------------------------------------------------------
MAX_FAILED_LOGINS = 5            # lock account after this many wrong passwords
LOGIN_LOCK_MINUTES = 15
MAX_FAILED_PINS = 5              # lock PIN entry after this many wrong PINs
PIN_LOCK_MINUTES = 15
OWNER_PIN_TOKEN_MINUTES = 15     # how long a PIN-verified Reports unlock lasts

# ---- CORS (React dev server) ---------------------------------------------
CORS_ALLOWED_ORIGINS = [
    o for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",") if o
]
CORS_ALLOW_HEADERS = [
    "accept", "authorization", "content-type", "origin", "x-requested-with",
    "x-owner-pin-token",
]

# ---- Cloud synchronization ------------------------------------------------
SYNC_CLOUD_URL = os.environ.get("SYNC_CLOUD_URL", "").rstrip("/")
SYNC_CLOUD_TOKEN = os.environ.get("SYNC_CLOUD_TOKEN", "")
SYNC_DEVICE_ID = os.environ.get("SYNC_DEVICE_ID", "")
SYNC_INTERVAL_SECONDS = int(os.environ.get("SYNC_INTERVAL_SECONDS", "300"))

if DEPLOYMENT_MODE == "cloud" and not DEBUG:
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
else:
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
