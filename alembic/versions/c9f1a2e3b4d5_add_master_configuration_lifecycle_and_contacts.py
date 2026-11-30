"""add_master_configuration_lifecycle_and_contacts

Revision ID: c9f1a2e3b4d5
Revises: 7a8e9f1b2c3d
Create Date: 2026-11-01 12:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c9f1a2e3b4d5'
down_revision: Union[str, None] = '7a8e9f1b2c3d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    # 1. Update editions table
    if 'editions' in tables:
        # Pre-index data hygiene: Ensure only 1 edition is active (keep '2026-27' or highest ID active)
        is_postgres = bind.dialect.name == "postgresql"
        active_filter = "is_active = true" if is_postgres else "is_active = 1"
        active_ids = [r[0] for r in bind.execute(sa.text(f"SELECT id FROM editions WHERE {active_filter} ORDER BY id DESC")).fetchall()]
        if len(active_ids) > 1:
            keep_id = active_ids[0]
            deactivate_val = "false" if is_postgres else "0"
            for act_id in active_ids[1:]:
                bind.execute(sa.text(f"UPDATE editions SET is_active = {deactivate_val} WHERE id = {act_id}"))

        ed_cols = [c['name'] for c in insp.get_columns('editions')]
        with op.batch_alter_table('editions', schema=None) as batch_op:
            if 'archived_at' not in ed_cols:
                batch_op.add_column(sa.Column('archived_at', sa.DateTime(), nullable=True))
            # Create partial unique index ensuring only one active edition
            indexes = [idx['name'] for idx in insp.get_indexes('editions')]
            if 'uq_single_active_edition' not in indexes:
                batch_op.create_index(
                    'uq_single_active_edition',
                    ['is_active'],
                    unique=True,
                    sqlite_where=sa.text('is_active = 1'),
                    postgresql_where=sa.text('is_active = true')
                )

    # 2. Update districts table
    if 'districts' in tables:
        dist_cols = [c['name'] for c in insp.get_columns('districts')]
        with op.batch_alter_table('districts', schema=None) as batch_op:
            if 'is_active' not in dist_cols:
                batch_op.add_column(sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False))

    # 3. Update institutions table
    if 'institutions' in tables:
        inst_cols = [c['name'] for c in insp.get_columns('institutions')]
        with op.batch_alter_table('institutions', schema=None) as batch_op:
            if 'affiliation_details' not in inst_cols:
                batch_op.add_column(sa.Column('affiliation_details', sa.String(length=200), nullable=True))
            if 'principal_name' not in inst_cols:
                batch_op.add_column(sa.Column('principal_name', sa.String(length=100), nullable=True))
            if 'principal_designation' not in inst_cols:
                batch_op.add_column(sa.Column('principal_designation', sa.String(length=100), server_default='Principal', nullable=True))
            if 'contact_email' not in inst_cols:
                batch_op.add_column(sa.Column('contact_email', sa.String(length=100), nullable=True))
            if 'contact_phone' not in inst_cols:
                batch_op.add_column(sa.Column('contact_phone', sa.String(length=30), nullable=True))

    # 4. Update departments table
    if 'departments' in tables:
        dept_cols = [c['name'] for c in insp.get_columns('departments')]
        with op.batch_alter_table('departments', schema=None) as batch_op:
            if 'is_active' not in dept_cols:
                batch_op.add_column(sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False))


def downgrade() -> None:
    pass
