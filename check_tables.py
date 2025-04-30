"""
Script to check database tables in Django.
"""

import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.settings')
django.setup()

from django.db import connection

def list_tables():
    """List all tables in the database."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;")
        tables = cursor.fetchall()
        print("Database tables:")
        for table in tables:
            print(f"- {table[0]}")

if __name__ == '__main__':
    list_tables()
