"""
Production settings for OrgMatrix project.
"""

import os
import dj_database_url
from .settings import *  # Import base settings

# Override base settings for production

# Security settings
DEBUG = False
SECRET_KEY = os.environ.get('SECRET_KEY')

# Allowed hosts - get from environment variable or default to Heroku domain
ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '').split(',')
# Add Heroku domain to allowed hosts if not already included
heroku_domain = 'orgmatrix-15f827324ad8.herokuapp.com'
if heroku_domain not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(heroku_domain)
# Always allow empty strings to be removed
ALLOWED_HOSTS = [host for host in ALLOWED_HOSTS if host]

# Database configuration - use DATABASE_URL environment variable
DATABASES = {
    'default': dj_database_url.config(
        default=os.environ.get('DATABASE_URL'),
        conn_max_age=600,
        ssl_require=True,
    )
}

# Static files configuration
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Security settings
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# CSRF settings - allow Heroku domain
heroku_domain = 'orgmatrix-15f827324ad8.herokuapp.com'
CSRF_TRUSTED_ORIGINS = [f'https://{heroku_domain}']

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
    },
}

# AI model configuration from environment variables
DEFAULT_LLM_PROVIDER = os.environ.get('DEFAULT_LLM_PROVIDER', 'openai')
DEFAULT_MODEL_NAME = os.environ.get('DEFAULT_MODEL_NAME', 'gpt-4o')

# Cache configuration (optional - uncomment if needed)
# CACHES = {
#     'default': {
#         'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
#         'LOCATION': 'django_cache',
#     }
# }
