"""Ignore earlier purchases after a preference reset."""
from alembic import op
import sqlalchemy as sa

revision = "aa5010000003"
down_revision = "aa5010000002"


def upgrade():
    op.add_column("user_profiles", sa.Column("memory_since", sa.DateTime(timezone=True)))


def downgrade():
    op.drop_column("user_profiles", "memory_since")
