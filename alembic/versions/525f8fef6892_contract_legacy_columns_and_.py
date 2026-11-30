"""contract_legacy_columns_and_relationships

Revision ID: 525f8fef6892
Revises: 953e266d13f7
Create Date: 2026-11-02 14:22:50.962248

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '525f8fef6892'
down_revision: Union[str, None] = '953e266d13f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    # PostgreSQL safety guard: prevent migration DDL from deadlocking production transactions
    if is_postgres:
        op.execute(sa.text("SET lock_timeout = '10s'"))
        op.execute(sa.text("SET statement_timeout = '30s'"))

    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    # 1. Contraction of 'institutions': drop edition_id column and foreign key
    if 'institutions' in tables:
        inst_cols = {c['name'] for c in insp.get_columns('institutions')}
        if 'edition_id' in inst_cols:
            inst_indexes = {idx['name'] for idx in insp.get_indexes('institutions')}
            with op.batch_alter_table('institutions', schema=None) as batch_op:
                if 'ix_institutions_edition_id' in inst_indexes:
                    batch_op.drop_index('ix_institutions_edition_id')
                batch_op.drop_column('edition_id')

    # 2. Contraction of 'districts': drop zone_id column and foreign key, add unique constraint on name
    if 'districts' in tables:
        dist_cols = {c['name'] for c in insp.get_columns('districts')}
        if 'zone_id' in dist_cols:
            dist_indexes = {idx['name'] for idx in insp.get_indexes('districts')}
            with op.batch_alter_table('districts', schema=None) as batch_op:
                if 'ix_districts_zone_id' in dist_indexes:
                    batch_op.drop_index('ix_districts_zone_id')
                batch_op.drop_column('zone_id')
                batch_op.create_unique_constraint('uq_district_name', ['name'])

    # 3. Contraction of 'zones': drop edition_id column and foreign key, add unique constraint on code
    if 'zones' in tables:
        zone_cols = {c['name'] for c in insp.get_columns('zones')}
        if 'edition_id' in zone_cols:
            zone_indexes = {idx['name'] for idx in insp.get_indexes('zones')}
            with op.batch_alter_table('zones', schema=None) as batch_op:
                if 'ix_zones_edition_id' in zone_indexes:
                    batch_op.drop_index('ix_zones_edition_id')
                batch_op.drop_column('edition_id')
                batch_op.create_unique_constraint('uq_zone_code', ['code'])


def downgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute(sa.text("SET lock_timeout = '10s'"))
        op.execute(sa.text("SET statement_timeout = '30s'"))

    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    # 1. Reverse 'zones' contraction: re-add edition_id
    if 'zones' in tables:
        zone_cols = {c['name'] for c in insp.get_columns('zones')}
        if 'edition_id' not in zone_cols:
            with op.batch_alter_table('zones', schema=None) as batch_op:
                batch_op.drop_constraint('uq_zone_code', type_='unique')
                batch_op.add_column(sa.Column('edition_id', sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    'fk_zones_edition_id_editions',
                    'editions',
                    ['edition_id'],
                    ['id'],
                    ondelete='CASCADE'
                )
                batch_op.create_index('ix_zones_edition_id', ['edition_id'], unique=False)
                batch_op.create_unique_constraint('uq_zone_edition_code', ['edition_id', 'code'])

    # 2. Reverse 'districts' contraction: re-add zone_id
    if 'districts' in tables:
        dist_cols = {c['name'] for c in insp.get_columns('districts')}
        if 'zone_id' not in dist_cols:
            with op.batch_alter_table('districts', schema=None) as batch_op:
                batch_op.drop_constraint('uq_district_name', type_='unique')
                batch_op.add_column(sa.Column('zone_id', sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    'fk_districts_zone_id_zones',
                    'zones',
                    ['zone_id'],
                    ['id'],
                    ondelete='CASCADE'
                )
                batch_op.create_index('ix_districts_zone_id', ['zone_id'], unique=False)
                batch_op.create_unique_constraint('uq_district_zone_name', ['zone_id', 'name'])

    # 3. Reverse 'institutions' contraction: re-add edition_id
    if 'institutions' in tables:
        inst_cols = {c['name'] for c in insp.get_columns('institutions')}
        if 'edition_id' not in inst_cols:
            with op.batch_alter_table('institutions', schema=None) as batch_op:
                batch_op.add_column(sa.Column('edition_id', sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    'fk_institutions_edition_id_editions',
                    'editions',
                    ['edition_id'],
                    ['id'],
                    ondelete='CASCADE'
                )
                batch_op.create_index('ix_institutions_edition_id', ['edition_id'], unique=False)
