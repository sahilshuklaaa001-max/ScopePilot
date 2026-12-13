from alembic import context
from app.project_store.database import engine
from app.project_store.models import Base

target_metadata = Base.metadata

if context.is_offline_mode():
    context.configure(url=str(engine().url), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with engine().connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
