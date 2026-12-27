"""Owner-scoped conversations and durable turn log."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "aa5010000001"
down_revision = "0c83ff66377f"


def upgrade():
    op.create_table(
        "conversations",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "user_id", sa.UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
        ),
        sa.Column("title", sa.String(96), nullable=False),
        sa.Column("constraints", JSONB, nullable=False),
        sa.Column("pending", sa.Text),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "chat_turns",
        sa.Column("id", sa.UUID, primary_key=True),
        sa.Column(
            "conversation_id",
            sa.UUID,
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("events", JSONB, nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("finished", sa.Boolean, nullable=False),
    )


def downgrade():
    op.drop_table("chat_turns")
    op.drop_table("conversations")
