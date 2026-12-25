from alembic import context
from flask import current_app

db = current_app.extensions["migrate"].db
with db.engine.connect() as conn:
    context.configure(connection=conn, target_metadata=db.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
