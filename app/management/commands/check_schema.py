from django.core.management.base import BaseCommand
from django.db import connection

class Command(BaseCommand):
    help = 'Checks database schema and lists tables'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            # List all tables
            cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name;")
            tables = cursor.fetchall()
            self.stdout.write("Database tables:")
            for table in tables:
                self.stdout.write(f"- {table[0]}")

            # Check if app_person table exists
            cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_name='app_person';")
            count = cursor.fetchone()[0]
            if count > 0:
                self.stdout.write(self.style.SUCCESS("app_person table exists"))
                
                # Check columns in app_person
                cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='app_person' ORDER BY column_name;")
                columns = cursor.fetchall()
                self.stdout.write("app_person columns:")
                for column in columns:
                    self.stdout.write(f"  - {column[0]}")
            else:
                self.stdout.write(self.style.ERROR("app_person table does NOT exist"))
                
            # Check Django migrations table
            cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='public' AND table_name='django_migrations';")
            count = cursor.fetchone()[0]
            if count > 0:
                self.stdout.write(self.style.SUCCESS("django_migrations table exists"))
                
                # List applied migrations
                cursor.execute("SELECT app, name FROM django_migrations ORDER BY app, name;")
                migrations = cursor.fetchall()
                self.stdout.write("Applied migrations:")
                for migration in migrations:
                    self.stdout.write(f"  - {migration[0]}.{migration[1]}")
            else:
                self.stdout.write(self.style.ERROR("django_migrations table does NOT exist"))
