"""teaching assignments: teacher, subject, session type, group and hours, the input of the generation

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('teaching_assignments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('teacher_id', sa.Integer(), nullable=False),
    sa.Column('subject_id', sa.Integer(), nullable=False),
    sa.Column('session_type_id', sa.Integer(), nullable=False),
    sa.Column('group_id', sa.Integer(), nullable=False),
    sa.Column('planned_hours', sa.Numeric(precision=6, scale=2), nullable=False),
    sa.Column('room_type', sa.String(length=50), nullable=True),
    sa.CheckConstraint('planned_hours > 0', name=op.f('teaching_assignments_planned_hours_check')),
    sa.ForeignKeyConstraint(['group_id'], ['groups.id'], name=op.f('teaching_assignments_group_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_type_id'], ['session_types.id'], name=op.f('teaching_assignments_session_type_id_fkey'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['subject_id'], ['subjects.id'], name=op.f('teaching_assignments_subject_id_fkey'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['teacher_id'], ['users.id'], name=op.f('teaching_assignments_teacher_id_fkey'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('teaching_assignments_pkey')),
    sa.UniqueConstraint('subject_id', 'session_type_id', 'group_id', name=op.f('teaching_assignments_subject_id_session_type_id_group_id_key'))
    )


def downgrade() -> None:
    op.drop_table('teaching_assignments')
