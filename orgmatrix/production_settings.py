"""
Django production settings for orgmatrix project.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/topics/settings/

For the full list of settings and their values, see
https://docs.djangoproject.com/en/5.2/ref/settings/
"""

from pathlib import Path
import os
import dj_database_url
from decouple import config
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Check if running on Heroku
is_heroku = 'heroku' in os.environ.get('DYNO', '')

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    raise RuntimeError(
        "The SECRET_KEY environment variable must be set in production. "
        "Generate one with:\n"
        "  python -c \"from django.core.management.utils import get_random_secret_key; "
        "print(get_random_secret_key())\""
    )

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config('DEBUG', default=False, cast=bool)

# ALLOWED_HOSTS comes from a comma-separated env var. We always also allow the
# platform's wildcard subdomain so a new dyno hostname never triggers
# DisallowedHost again. Set ALLOWED_HOSTS in your platform's config to lock this
# down to your exact domain(s).
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', '').split(',') if h.strip()]
for _wildcard in ('.herokuapp.com', '.onrender.com', '.railway.app'):
    if _wildcard not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_wildcard)

# CSRF trusted origins must be full scheme://host. Mirror ALLOWED_HOSTS,
# translating a leading-dot wildcard host into a CSRF wildcard origin.
CSRF_TRUSTED_ORIGINS = [
    (f"https://*{h}" if h.startswith('.') else f"https://{h}")
    for h in ALLOWED_HOSTS
]

# Security settings for production
# HTTPS/SSL settings
SECURE_SSL_REDIRECT = True
# Heroku/Render/Railway terminate TLS at their router and forward over HTTP with
# this header. Without it, request.is_secure() is always False and
# SECURE_SSL_REDIRECT causes an infinite redirect loop.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Base URL used when building absolute links in notification emails
SITE_URL = os.environ.get('SITE_URL', '')

# Ensure correct static file storage for production
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'storages',
    'app.templatetags',
    'app',
]

# LLM settings
DEFAULT_LLM_PROVIDER = config('DEFAULT_LLM_PROVIDER', default='openai')
DEFAULT_MODEL_NAME = config('DEFAULT_MODEL_NAME', default='gpt-4o')

# Define which backends to use for async views
DJANGO_ASYNC_STRATEGY = 'threads'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # For static file serving
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'orgmatrix.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'orgmatrix.wsgi.application'


# Database
# https://docs.djangoproject.com/en/5.2/ref/settings/#databases

# Use PostgreSQL database from DATABASE_URL environment variable
# This is automatically set by Heroku
database_url = os.environ.get('DATABASE_URL')
if database_url:
    DATABASES = {
        'default': dj_database_url.parse(
            database_url,
            conn_max_age=600,
            ssl_require=True,
        )
    }
else:
    # Fallback for local development
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = 'static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files (Uploaded files)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Authentication settings
# Without these, LOGIN_URL falls back to Django's default ('/accounts/login/'),
# so @login_required redirects to a path that does not exist (the real login
# view is the 'login' URL name at /auth/login/) and the browser gets a 404.
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'home'   # Redirect to home page after login
LOGOUT_REDIRECT_URL = 'home'  # Redirect to home page after logout

# Email settings (for password reset)
# Default to the console backend. If EMAIL_HOST is configured in the
# environment, switch to real SMTP delivery (see below).
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='webmaster@localhost')


# ---------------------------------------------------------------------------
# Optional, env-flagged production integrations.
#
# Every block below is gated on the *presence* of an environment variable.
# When the relevant var is absent, the default local/prod behavior configured
# above is left completely unchanged.
# ---------------------------------------------------------------------------

# --- S3 media storage (django-storages) ------------------------------------
# Enabled only when AWS_STORAGE_BUCKET_NAME is set. WhiteNoise continues to
# serve static files in all cases; only the DEFAULT (media) storage is moved
# to S3. Heroku's filesystem is ephemeral, so user uploads need S3 to persist.
AWS_STORAGE_BUCKET_NAME = os.environ.get('AWS_STORAGE_BUCKET_NAME')
if AWS_STORAGE_BUCKET_NAME:
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
    AWS_S3_REGION_NAME = os.environ.get('AWS_S3_REGION_NAME')
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = False

    # Django 5.2 storage configuration: route DEFAULT (media) storage to S3,
    # keep WhiteNoise's compressed-manifest backend for static files.
    STORAGES = {
        'default': {
            'BACKEND': 'storages.backends.s3.S3Storage',
        },
        'staticfiles': {
            'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage',
        },
    }

# --- SMTP email -------------------------------------------------------------
# Enabled only when EMAIL_HOST is set. Otherwise the console backend above is
# kept (emails are printed to the logs).
EMAIL_HOST = os.environ.get('EMAIL_HOST')
if EMAIL_HOST:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_PORT = config('EMAIL_PORT', default=587, cast=int)
    EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
    EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
    EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=True, cast=bool)

# --- Sentry error monitoring ------------------------------------------------
# Enabled only when SENTRY_DSN is set. The import is guarded so a missing
# sentry-sdk package never crashes startup.
SENTRY_DSN = os.environ.get('SENTRY_DSN')
if SENTRY_DSN:
    try:
        import sentry_sdk
        from sentry_sdk.integrations.django import DjangoIntegration

        sentry_sdk.init(
            dsn=SENTRY_DSN,
            integrations=[DjangoIntegration()],
            send_default_pii=False,
        )
    except ImportError:
        # sentry-sdk not installed; skip monitoring rather than failing to boot.
        pass

# --- Logging ----------------------------------------------------------------
# Log to the console (stdout) at INFO. Heroku captures stdout/stderr into its
# log stream, so this is the platform-friendly way to surface app logs.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{levelname}] {asctime} {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
