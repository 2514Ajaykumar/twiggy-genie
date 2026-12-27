"""Multiple historical carts per user. Retain the partial unique active index."""

from alembic import op

revision = "aa5010000002"
down_revision = "aa5010000001"


def upgrade():
    op.drop_constraint("uq_one_active_cart_per_user", "carts", type_="unique")


def downgrade():
    op.create_unique_constraint("uq_one_active_cart_per_user", "carts", ["user_id", "active"])
