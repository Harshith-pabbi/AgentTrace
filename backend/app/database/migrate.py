import os
from pathlib import Path

import psycopg


MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"


def apply_migrations(database_url=None):
    database_url = database_url or os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    if not MIGRATIONS_DIR.exists():
        raise RuntimeError(f"Migration directory not found: {MIGRATIONS_DIR}")

    migration_files = sorted(MIGRATIONS_DIR.glob("*.sql"))

    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cursor:
            # Prevent concurrent application instances from running migrations.
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                (728194621034,),
            )

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            for migration_file in migration_files:
                version = migration_file.name

                cursor.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = %s",
                    (version,),
                )

                if cursor.fetchone():
                    print(f"Already applied: {version}")
                    continue

                sql = migration_file.read_text(encoding="utf-8-sig")

                if not sql.strip():
                    raise RuntimeError(f"Migration is empty: {version}")

                print(f"Applying: {version}")

                cursor.execute(sql, prepare=False)

                cursor.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (version,),
                )

                print(f"Applied successfully: {version}")

    print("Database migrations completed.")


if __name__ == "__main__":
    apply_migrations()
