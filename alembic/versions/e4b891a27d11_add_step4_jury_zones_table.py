"""add_step4_jury_zones_table

Revision ID: e4b891a27d11
Revises: 2eb09d98cb9e
Create Date: 2026-10-31 16:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e4b891a27d11'
down_revision: Union[str, None] = '2eb09d98cb9e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()
    if 'jury_zones' not in tables:
        op.create_table(
            'jury_zones',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('zone_id', sa.Integer(), nullable=False),
            sa.Column('is_temporary_floating', sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column('authorized_by_admin_id', sa.Integer(), nullable=True),
            sa.Column('expires_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['authorized_by_admin_id'], ['users.id'], ondelete='SET NULL'),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id', 'zone_id', name='uq_jury_zone')
        )
        with op.batch_alter_table('jury_zones', schema=None) as batch_op:
            batch_op.create_index(batch_op.f('ix_jury_zones_user_id'), ['user_id'], unique=False)
            batch_op.create_index(batch_op.f('ix_jury_zones_zone_id'), ['zone_id'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()
    if 'jury_zones' in tables:
        with op.batch_alter_table('jury_zones', schema=None) as batch_op:
            batch_op.drop_index(batch_op.f('ix_jury_zones_zone_id'))
            batch_op.drop_index(batch_op.f('ix_jury_zones_user_id'))
        op.drop_table('jury_zones')
