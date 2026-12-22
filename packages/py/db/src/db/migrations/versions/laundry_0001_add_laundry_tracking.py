"""add laundry tracking tables

Revision ID: laundry_0001
Revises:
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "laundry_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = ("laundry",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "list_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.UniqueConstraint("kind", "name", name="uq_list_options_kind_name"),
    )
    op.create_index("ix_list_options_kind", "list_options", ["kind"])
    op.create_table(
        "washer_states",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(length=100), nullable=False),
    )
    op.create_table(
        "baskets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=100), nullable=False),
        sa.Column("location", sa.String(length=100), nullable=False),
        sa.UniqueConstraint("name", name="uq_baskets_name"),
    )
    op.create_table(
        "laundry_cycles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("basket_id", sa.Integer(), nullable=False),
        sa.Column("season", sa.String(length=20), nullable=False),
        sa.Column("hung_up_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["basket_id"], ["baskets.id"]),
    )
    op.create_index("ix_laundry_cycles_basket_id", "laundry_cycles", ["basket_id"])
    op.create_index("ix_laundry_cycles_season", "laundry_cycles", ["season"])
    op.execute(
        "INSERT INTO list_options (kind, name) VALUES "
        "('washer_status', 'idle'), "
        "('washer_status', 'washing'), "
        "('washer_status', 'done'), "
        "('washer_status', 'error'), "
        "('basket_status', 'empty'), "
        "('basket_status', 'dirty'), "
        "('basket_status', 'washing'), "
        "('basket_status', 'drying'), "
        "('basket_status', 'ready'), "
        "('location', 'attic'), "
        "('location', 'bathroom'), "
        "('location', 'laundry room')"
    )
    op.execute("INSERT INTO washer_states (id, status) VALUES (1, 'idle')")


def downgrade() -> None:
    op.drop_table("laundry_cycles")
    op.drop_table("baskets")
    op.drop_table("washer_states")
    op.drop_table("list_options")
