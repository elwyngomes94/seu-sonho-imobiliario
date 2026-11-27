"""Configurações do projeto SEU SONHO IMOBILIÁRIO."""
from __future__ import annotations

import sys
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .env import env, env_bool, env_float, env_int, env_list, load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEBUG = env_bool("DEBUG", False)
TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
SECRET_KEY = env("SECRET_KEY") or ""
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "dev-insecure-key-altere-em-producao"
    else:
        raise ImproperlyConfigured("Defina SECRET_KEY no ambiente (.env).")

ON_VERCEL = bool(env("VERCEL"))
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "")
_vercel_host = env("VERCEL_PROJECT_PRODUCTION_URL") or env("VERCEL_URL") or ""
SITE_URL = (env("SITE_URL") or (f"https://{_vercel_host}" if _vercel_host else "http://localhost:8000")).rstrip("/")
if ON_VERCEL:
    ALLOWED_HOSTS += [".vercel.app"]
    CSRF_TRUSTED_ORIGINS += ["https://*.vercel.app"]

# ---------------------------------------------------------------------------
# Aplicações
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    # Terceiros
    "rest_framework",
    "rest_framework.authtoken",
    "django_filters",
    # Projeto
    "apps.core",
    "apps.accounts",
    "apps.brokers",
    "apps.properties",
    "apps.clients",
    "apps.appointments",
    "apps.leads",
    "apps.crm",
    "apps.proposals",
    "apps.notifications",
    "apps.reports",
    "apps.videos",
    "apps.website",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
            ],
        },
    }
]

# ---------------------------------------------------------------------------
# Banco de dados — PostgreSQL (SQLite apenas para testes rápidos locais)
# ---------------------------------------------------------------------------
DATABASE_URL = env("DATABASE_URL") or env("POSTGRES_URL") or ""

if DATABASE_URL:
    from urllib.parse import parse_qsl, unquote, urlparse

    _db = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": _db.path.lstrip("/"),
            "USER": unquote(_db.username or ""),
            "PASSWORD": unquote(_db.password or ""),
            "HOST": _db.hostname,
            "PORT": str(_db.port or 5432),
            "OPTIONS": dict(parse_qsl(_db.query)),
            # Ambiente serverless: sem conexões persistentes (o pooler do Neon cuida disso).
            "CONN_MAX_AGE": 0 if ON_VERCEL else env_int("DB_CONN_MAX_AGE", 60),
            "CONN_HEALTH_CHECKS": True,
        }
    }
elif env_bool("USE_SQLITE", False):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB", "seusonho"),
            "USER": env("POSTGRES_USER", "seusonho"),
            "PASSWORD": env("POSTGRES_PASSWORD", ""),
            "HOST": env("POSTGRES_HOST", "localhost"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
            "CONN_HEALTH_CHECKS": True,
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Argon2 primeiro (mais robusto); PBKDF2 como alternativa compatível.
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:redirect"
LOGOUT_REDIRECT_URL = "website:home"

# ---------------------------------------------------------------------------
# Internacionalização
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
USE_THOUSAND_SEPARATOR = True

# ---------------------------------------------------------------------------
# Arquivos estáticos e mídia
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
# MEDIA_STORAGE=database guarda fotos e documentos no PostgreSQL (ideal para hospedagem serverless,
# como o Vercel, cujo disco é temporário). Padrão: sistema de arquivos.
MEDIA_STORAGE = env("MEDIA_STORAGE", "database" if ON_VERCEL else "filesystem")
STORAGES = {
    "default": {
        "BACKEND": "apps.core.storage.DatabaseStorage" if MEDIA_STORAGE == "database"
        else "django.core.files.storage.FileSystemStorage"
    },
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG or TESTING or ON_VERCEL
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        )
    },
}
# No Vercel o WhiteNoise serve os arquivos estáticos direto das pastas do projeto.
WHITENOISE_USE_FINDERS = ON_VERCEL or DEBUG

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 60 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 60
MAX_IMAGE_UPLOAD_MB = env_int("MAX_IMAGE_UPLOAD_MB", 10)
MAX_DOCUMENT_UPLOAD_MB = env_int("MAX_DOCUMENT_UPLOAD_MB", 15)
MAX_VIDEO_UPLOAD_MB = env_int("MAX_VIDEO_UPLOAD_MB", 200)

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticatedOrReadOnly"],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "120/min",
        "user": "600/min",
        "public_forms": "20/hour",
    },
}

# ---------------------------------------------------------------------------
# E-mail
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "SEU SONHO IMOBILIÁRIO <contato@seusonhoimobiliario.com.br>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
ADMIN_NOTIFICATION_EMAILS = env_list("ADMIN_NOTIFICATION_EMAILS", "")

# ---------------------------------------------------------------------------
# WhatsApp Business Cloud API (Meta) — API oficial
# ---------------------------------------------------------------------------
WHATSAPP_ENABLED = env_bool("WHATSAPP_ENABLED", False)
WHATSAPP_API_VERSION = env("WHATSAPP_API_VERSION", "v21.0")
WHATSAPP_PHONE_NUMBER_ID = env("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_ACCESS_TOKEN = env("WHATSAPP_ACCESS_TOKEN", "")
WHATSAPP_TEMPLATE_LANGUAGE = env("WHATSAPP_TEMPLATE_LANGUAGE", "pt_BR")
WHATSAPP_TEMPLATE_VISIT_CONFIRMED = env("WHATSAPP_TEMPLATE_VISIT_CONFIRMED", "")
WHATSAPP_TEMPLATE_VISIT_REMINDER = env("WHATSAPP_TEMPLATE_VISIT_REMINDER", "")

# ---------------------------------------------------------------------------
# Regras de negócio
# ---------------------------------------------------------------------------
VISIT_DURATION_MINUTES = env_int("VISIT_DURATION_MINUTES", 60)
VISIT_START_HOUR = env_int("VISIT_START_HOUR", 8)
VISIT_END_HOUR = env_int("VISIT_END_HOUR", 18)
# 0 = segunda ... 6 = domingo
VISIT_WEEKDAYS = [int(d) for d in env_list("VISIT_WEEKDAYS", "0,1,2,3,4,5")]
VISIT_MIN_ADVANCE_HOURS = env_int("VISIT_MIN_ADVANCE_HOURS", 2)
VISIT_REMINDER_HOURS = env_int("VISIT_REMINDER_HOURS", 24)
MATCH_MIN_SCORE = env_int("MATCH_MIN_SCORE", 55)
COMMISSION_RATE_SALE = env_float("COMMISSION_RATE_SALE", 0.06)
COMMISSION_RATE_RENT = env_float("COMMISSION_RATE_RENT", 1.0)  # 1 aluguel
COMPARE_MAX_ITEMS = 3
# Vercel roda várias instâncias com cache local: lê sempre do banco para refletir edições na hora.
SITE_SETTINGS_CACHE_SECONDS = 0 if ON_VERCEL else 300
AUTO_VIDEO_ON_PUBLISH = env_bool("AUTO_VIDEO_ON_PUBLISH", True)

# ---------------------------------------------------------------------------
# SEO / Analytics
# ---------------------------------------------------------------------------
GOOGLE_ANALYTICS_ID = env("GOOGLE_ANALYTICS_ID", "")
GOOGLE_SITE_VERIFICATION = env("GOOGLE_SITE_VERIFICATION", "")

# ---------------------------------------------------------------------------
# Segurança
# ---------------------------------------------------------------------------
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # o JS lê o token para requisições AJAX
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

if TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # testes mais rápidos

if not DEBUG and not TESTING:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", not ON_VERCEL)  # o Vercel já força HTTPS
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 31536000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "[{asctime}] {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {"django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False}},
}
