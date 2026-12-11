"""family members

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-11 19:20:58.897944
"""
import sqlalchemy as sa

from alembic import op

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("env_key", sa.String(length=20), nullable=False),
        sa.Column("created", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.execute("INSERT INTO members (id, name, env_key, created) VALUES (1, 'Me', '', 0)")
    with op.batch_alter_table("portfolio_txns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("member_id", sa.Integer(), nullable=False, server_default="1"))
        batch_op.create_index(batch_op.f("ix_portfolio_txns_member_id"), ["member_id"], unique=False)
    # broker_holdings gets a longer primary key (member, source, symbol): copy the rows into a new table so nothing is lost
    op.create_table(
        "broker_holdings_new",
        sa.Column("member_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=8), nullable=False),
        sa.Column("isin", sa.String(length=16), nullable=False),
        sa.Column("qty", sa.Float(), nullable=False),
        sa.Column("avg_price", sa.Float(), nullable=False),
        sa.Column("ltp", sa.Float(), nullable=True),
        sa.Column("synced_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("member_id", "source", "symbol"),
    )
    op.execute("INSERT INTO broker_holdings_new (member_id, source, symbol, exchange, isin, qty, avg_price, ltp, synced_at) "
               "SELECT 1, source, symbol, exchange, isin, qty, avg_price, ltp, synced_at FROM broker_holdings")
    op.drop_table("broker_holdings")
    op.rename_table("broker_holdings_new", "broker_holdings")


def downgrade() -> None:
    op.create_table(
        "broker_holdings_old",
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=8), nullable=False),
        sa.Column("isin", sa.String(length=16), nullable=False),
        sa.Column("qty", sa.Float(), nullable=False),
        sa.Column("avg_price", sa.Float(), nullable=False),
        sa.Column("ltp", sa.Float(), nullable=True),
        sa.Column("synced_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("source", "symbol"),
    )
    op.execute("INSERT INTO broker_holdings_old SELECT source, symbol, exchange, isin, qty, avg_price, ltp, synced_at FROM broker_holdings WHERE member_id = 1")
    op.drop_table("broker_holdings")
    op.rename_table("broker_holdings_old", "broker_holdings")
    with op.batch_alter_table("portfolio_txns", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_portfolio_txns_member_id"))
        batch_op.drop_column("member_id")
    op.drop_table("members")
