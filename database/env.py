from alembic import context

from backend.store import engine
from database.v1 import schema

with engine.connect() as conn:
    context.configure(connection=conn, target_metadata=schema)
    with context.begin_transaction():
        context.run_migrations()
