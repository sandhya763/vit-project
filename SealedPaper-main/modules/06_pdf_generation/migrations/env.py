from alembic import context
from sqlalchemy import create_engine

from sealedpaper_pdf.config import get_settings
from sealedpaper_pdf.models import Base

options = dict(target_metadata=Base.metadata, version_table="pdf_alembic_version")
if context.is_offline_mode():
    context.configure(url=get_settings().database_url, literal_binds=True, **options)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(get_settings().database_url).connect() as connection:
        context.configure(connection=connection, **options)
        with context.begin_transaction():
            context.run_migrations()
