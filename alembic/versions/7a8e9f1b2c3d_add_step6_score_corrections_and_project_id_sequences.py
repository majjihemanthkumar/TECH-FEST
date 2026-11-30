"""add_step6_score_corrections_and_project_id_sequences

Revision ID: 7a8e9f1b2c3d
Revises: e4b891a27d11
Create Date: 2026-11-01 08:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7a8e9f1b2c3d'
down_revision: Union[str, None] = 'e4b891a27d11'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    # 1. Create score_correction_requests table if not present
    if 'score_correction_requests' not in tables:
        op.create_table(
            'score_correction_requests',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('jury_evaluation_id', sa.Integer(), nullable=False),
            sa.Column('criterion_score_id', sa.Integer(), nullable=False),
            sa.Column('old_score', sa.Numeric(precision=5, scale=2), nullable=False),
            sa.Column('new_score', sa.Numeric(precision=5, scale=2), nullable=False),
            sa.Column('reason', sa.Text(), nullable=False),
            sa.Column('requested_by_user_id', sa.Integer(), nullable=False),
            sa.Column('status', sa.String(length=30), server_default='PENDING', nullable=False),
            sa.Column('reviewed_by_user_id', sa.Integer(), nullable=True),
            sa.Column('rejection_reason', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('resolved_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['criterion_score_id'], ['criterion_scores.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['jury_evaluation_id'], ['jury_evaluations.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['requested_by_user_id'], ['users.id'], ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(['reviewed_by_user_id'], ['users.id'], ondelete='SET NULL'),
            sa.PrimaryKeyConstraint('id')
        )
        with op.batch_alter_table('score_correction_requests', schema=None) as batch_op:
            batch_op.create_index(batch_op.f('ix_score_correction_requests_criterion_score_id'), ['criterion_score_id'], unique=False)
            batch_op.create_index(batch_op.f('ix_score_correction_requests_jury_evaluation_id'), ['jury_evaluation_id'], unique=False)
            batch_op.create_index(batch_op.f('ix_score_correction_requests_requested_by_user_id'), ['requested_by_user_id'], unique=False)

    # 2. Create project_id_sequences table if not present
    if 'project_id_sequences' not in tables:
        op.create_table(
            'project_id_sequences',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('edition_id', sa.Integer(), nullable=False),
            sa.Column('zone_code', sa.String(length=10), nullable=False),
            sa.Column('last_sequence', sa.Integer(), server_default='0', nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['edition_id'], ['editions.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('edition_id', 'zone_code', name='uq_project_id_sequence_edition_zone')
        )
        with op.batch_alter_table('project_id_sequences', schema=None) as batch_op:
            batch_op.create_index(batch_op.f('ix_project_id_sequences_edition_id'), ['edition_id'], unique=False)
            batch_op.create_index(batch_op.f('ix_project_id_sequences_zone_code'), ['zone_code'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    if 'project_id_sequences' in tables:
        with op.batch_alter_table('project_id_sequences', schema=None) as batch_op:
            batch_op.drop_index(batch_op.f('ix_project_id_sequences_zone_code'))
            batch_op.drop_index(batch_op.f('ix_project_id_sequences_edition_id'))
        op.drop_table('project_id_sequences')

    if 'score_correction_requests' in tables:
        with op.batch_alter_table('score_correction_requests', schema=None) as batch_op:
            batch_op.drop_index(batch_op.f('ix_score_correction_requests_requested_by_user_id'))
            batch_op.drop_index(batch_op.f('ix_score_correction_requests_jury_evaluation_id'))
            batch_op.drop_index(batch_op.f('ix_score_correction_requests_criterion_score_id'))
        op.drop_table('score_correction_requests')
