"""calendar periods: public holidays and breaks of an academic year

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('calendar_periods',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('academic_year_id', sa.Integer(), nullable=False),
    sa.Column('period_type', sa.String(length=20), nullable=False),
    sa.Column('label', sa.String(length=100), nullable=False),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('end_date', sa.Date(), nullable=False),
    sa.CheckConstraint('end_date >= start_date', name=op.f('calendar_periods_check')),
    sa.CheckConstraint("period_type IN ('PUBLIC_HOLIDAY', 'BREAK')", name=op.f('calendar_periods_period_type_check')),
    sa.ForeignKeyConstraint(['academic_year_id'], ['academic_years.id'], name=op.f('calendar_periods_academic_year_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('calendar_periods_pkey'))
    )


def downgrade() -> None:
    op.drop_table('calendar_periods')
