"""
WSGI config for orgmatrix project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

# Use production settings if DJANGO_ENVIRONMENT is set to 'production'
if os.environ.get('DJANGO_ENVIRONMENT') == 'production':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.production_settings')
else:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.settings')

application = get_wsgi_application()
