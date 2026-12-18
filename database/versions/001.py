from alembic import op

from database.v1 import schema

revision = "001"
down_revision = None


def upgrade():
    schema.create_all(op.get_bind())


def downgrade():
    schema.drop_all(op.get_bind())
