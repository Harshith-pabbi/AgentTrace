import os
from pathlib import Path
import psycopg


def main():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is missing.")

    migration_file = Path(__file__).resolve().parent / "migrations" / "001_create_trace_events.sql"

    if not migration_file.exists():
        raise FileNotFoundError(f"Migration file not found: {migration_file}")

    sql = migration_file.read_text(encoding="utf-8-sig")
    statements = [s.strip() for s in sql.split(";") if s.strip()]

    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            for statement in statements:
                cursor.execute(statement, prepare=False)

    print("Database migrations completed successfully.")


if __name__ == "__main__":
    main()
