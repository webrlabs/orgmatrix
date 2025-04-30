#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
import django

# Use production settings if DJANGO_ENVIRONMENT is set to 'production'
# or if DATABASE_URL is set (which happens automatically on Heroku)
if os.environ.get('DJANGO_ENVIRONMENT') == 'production' or os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.production_settings')
else:
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.settings')

django.setup()

def main():
    """Run administrative tasks."""
    
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
