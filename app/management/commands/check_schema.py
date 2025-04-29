from django.core.management.base import BaseCommand
from django.db import connection
from django.apps import apps
from django.db.migrations.recorder import MigrationRecorder

class Command(BaseCommand):
    help = 'Checks database schema and lists tables'

    def handle(self, *args, **options):
        # List all models in the app
        self.stdout.write("Django Models Available:")
        for model in apps.get_models():
            self.stdout.write(f"- {model._meta.db_table} ({model.__name__})")
        
        # Try to check if Person model can be used
        from app.models import Person
        try:
            count = Person.objects.count()
            self.stdout.write(self.style.SUCCESS(f"Person model is accessible, count: {count}"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error accessing Person model: {str(e)}"))
        
        # Check migrations
        try:
            migrations = MigrationRecorder.Migration.objects.all()
            self.stdout.write("Applied migrations:")
            for migration in migrations:
                self.stdout.write(f"  - {migration.app}.{migration.name}")
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error accessing migrations: {str(e)}"))
        
        # Use raw SQL with PostgreSQL-specific queries
        with connection.cursor() as cursor:
            try:
                cursor.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='public';")
                tables = cursor.fetchall()
                self.stdout.write("Database tables (from pg_catalog):")
                for table in tables:
                    self.stdout.write(f"- {table[0]}")
                    
                # Check if app_person table exists the PostgreSQL way
                cursor.execute("SELECT EXISTS(SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname='public' AND tablename='app_person');")
                exists = cursor.fetchone()[0]
                if exists:
                    self.stdout.write(self.style.SUCCESS("app_person table exists in PostgreSQL"))
                    
                    # List columns
                    cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='app_person';")
                    columns = cursor.fetchall()
                    self.stdout.write("app_person columns:")
                    for column in columns:
                        self.stdout.write(f"  - {column[0]}")
                else:
                    self.stdout.write(self.style.ERROR("app_person table does NOT exist in PostgreSQL"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"SQL Error: {str(e)}"))
