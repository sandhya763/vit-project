"""Create the databases named in .env (if missing) and apply migrations.

    python -m scripts.init_db
"""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, make_url, text

from app.core.config import get_settings

ROOT = Path(__file__).resolve().parents[1]


def create_database(url_text: str) -> None:
    url = make_url(url_text)
    engine = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            found = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
            )
            if found:
                print(f"Database {url.database} already exists")
                return
            name = engine.dialect.identifier_preparer.quote(url.database)
            connection.execute(text(f"CREATE DATABASE {name} ENCODING 'UTF8' TEMPLATE template0"))
            print(f"Created database {url.database}")
    finally:
        engine.dispose()


def main() -> None:
    load_dotenv(ROOT / ".env")
    create_database(get_settings().database_url.get_secret_value())
    if os.environ.get("TEST_DATABASE_URL"):
        create_database(os.environ["TEST_DATABASE_URL"])
    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    print("Schema is up to date")


if __name__ == "__main__":
    main()
