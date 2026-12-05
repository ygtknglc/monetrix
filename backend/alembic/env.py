from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.models import Base

# Migrations run as the schema owner, never as the runtime role.
engine = create_engine(get_settings().migration_database_url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
