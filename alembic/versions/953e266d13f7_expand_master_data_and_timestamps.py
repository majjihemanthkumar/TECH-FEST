"""expand_master_data_and_timestamps

Revision ID: 953e266d13f7
Revises: c9f1a2e3b4d5
Create Date: 2026-11-02 09:50:37.071235

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '953e266d13f7'
down_revision: Union[str, None] = 'c9f1a2e3b4d5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 10 application tables lacking both created_at and updated_at
BOTH_TIMESTAMPS_TABLES = [
    "zones",
    "districts",
    "departments",
    "student_members",
    "mentors",
    "event_registrations",
    "jury_assignments",
    "jury_evaluations",
    "criterion_scores",
    "score_corrections",
]

# 1 table lacking created_at (has pre-existing updated_at)
CREATED_AT_ONLY_TABLES = [
    "project_id_sequences",
]

# 14 tables lacking updated_at (have pre-existing created_at)
UPDATED_AT_ONLY_TABLES = [
    "editions",
    "institutions",
    "users",
    "events",
    "progress_updates",
    "project_submission_versions",
    "project_validation_history",
    "score_correction_requests",
    "event_awards",
    "jury_zones",
    "validator_zones",
    "certificates",
    "notifications",
    "audit_logs",
]


def upgrade() -> None:
    bind = op.get_bind()

    # PostgreSQL safety guard: prevent migration DDL from deadlocking production transactions
    if bind.dialect.name == "postgresql":
        op.execute(sa.text("SET lock_timeout = '10s'"))
        op.execute(sa.text("SET statement_timeout = '30s'"))

    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    # 1. Create district_zone_mappings table
    if 'district_zone_mappings' not in tables:
        op.create_table(
            'district_zone_mappings',
            sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
            sa.Column('edition_id', sa.Integer(), nullable=False),
            sa.Column('district_id', sa.Integer(), nullable=False),
            sa.Column('zone_id', sa.Integer(), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.ForeignKeyConstraint(['district_id'], ['districts.id'], name='fk_district_zone_mappings_district_id_districts', ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(['edition_id'], ['editions.id'], name='fk_district_zone_mappings_edition_id_editions', ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(['zone_id'], ['zones.id'], name='fk_district_zone_mappings_zone_id_zones', ondelete='RESTRICT'),
            sa.PrimaryKeyConstraint('id', name='pk_district_zone_mappings'),
            sa.UniqueConstraint('edition_id', 'district_id', name='uq_district_zone_mapping_edition_district')
        )
        with op.batch_alter_table('district_zone_mappings', schema=None) as batch_op:
            batch_op.create_index('ix_district_zone_mappings_district_id', ['district_id'], unique=False)
            batch_op.create_index('ix_district_zone_mappings_edition_id', ['edition_id'], unique=False)
            batch_op.create_index('ix_district_zone_mappings_edition_zone', ['edition_id', 'zone_id'], unique=False)
            batch_op.create_index('ix_district_zone_mappings_zone_id', ['zone_id'], unique=False)
    else:
        # If created by metadata create_all in dev, ensure composite index exists
        dzm_indexes = {idx['name'] for idx in insp.get_indexes('district_zone_mappings')}
        if 'ix_district_zone_mappings_edition_zone' not in dzm_indexes:
            with op.batch_alter_table('district_zone_mappings', schema=None) as batch_op:
                batch_op.create_index('ix_district_zone_mappings_edition_zone', ['edition_id', 'zone_id'], unique=False)

    # 2. Add nullable projects.district_id snapshot column
    if 'projects' in tables:
        proj_cols = {c['name'] for c in insp.get_columns('projects')}
        if 'district_id' not in proj_cols:
            with op.batch_alter_table('projects', schema=None) as batch_op:
                batch_op.add_column(sa.Column('district_id', sa.Integer(), nullable=True))
                batch_op.create_foreign_key(
                    'fk_projects_district_id_districts',
                    'districts',
                    ['district_id'],
                    ['id'],
                    ondelete='RESTRICT'
                )
                batch_op.create_index('ix_projects_district_id', ['district_id'], unique=False)

    # 3. Add created_at and updated_at to tables lacking both
    for table_name in BOTH_TIMESTAMPS_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            with op.batch_alter_table(table_name, schema=None) as batch_op:
                if 'created_at' not in cols:
                    batch_op.add_column(sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))
                if 'updated_at' not in cols:
                    batch_op.add_column(sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))

    # 4. Add created_at to tables lacking only created_at
    for table_name in CREATED_AT_ONLY_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            if 'created_at' not in cols:
                with op.batch_alter_table(table_name, schema=None) as batch_op:
                    batch_op.add_column(sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))

    # 5. Add updated_at to tables lacking only updated_at
    for table_name in UPDATED_AT_ONLY_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            if 'updated_at' not in cols:
                with op.batch_alter_table(table_name, schema=None) as batch_op:
                    batch_op.add_column(sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()

    if bind.dialect.name == "postgresql":
        op.execute(sa.text("SET lock_timeout = '10s'"))
        op.execute(sa.text("SET statement_timeout = '30s'"))

    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    # 1. Drop updated_at from tables where updated_at was added
    for table_name in UPDATED_AT_ONLY_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            if 'updated_at' in cols:
                with op.batch_alter_table(table_name, schema=None) as batch_op:
                    batch_op.drop_column('updated_at')

    # 2. Drop created_at from tables where created_at was added
    for table_name in CREATED_AT_ONLY_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            if 'created_at' in cols:
                with op.batch_alter_table(table_name, schema=None) as batch_op:
                    batch_op.drop_column('created_at')

    # 3. Drop created_at and updated_at from tables where both were added
    for table_name in BOTH_TIMESTAMPS_TABLES:
        if table_name in tables:
            cols = {c['name'] for c in insp.get_columns(table_name)}
            with op.batch_alter_table(table_name, schema=None) as batch_op:
                if 'updated_at' in cols:
                    batch_op.drop_column('updated_at')
                if 'created_at' in cols:
                    batch_op.drop_column('created_at')

    # 4. Drop projects.district_id, FK, and index
    if 'projects' in tables:
        proj_cols = {c['name'] for c in insp.get_columns('projects')}
        if 'district_id' in proj_cols:
            with op.batch_alter_table('projects', schema=None) as batch_op:
                batch_op.drop_index('ix_projects_district_id')
                batch_op.drop_constraint('fk_projects_district_id_districts', type_='foreignkey')
                batch_op.drop_column('district_id')

    # 5. Drop district_zone_mappings table
    if 'district_zone_mappings' in tables:
        op.drop_table('district_zone_mappings')
