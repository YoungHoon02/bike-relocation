"""create raw tables

Revision ID: 0001
Revises: 
Create Date: 2026-12-03 13:51:30.863590

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('raw_load_files',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('file_kind', sa.String(length=20), nullable=False),
    sa.Column('file_name', sa.String(length=255), nullable=False),
    sa.Column('sha256', sa.CHAR(length=64), nullable=False),
    sa.Column('row_count', sa.Integer(), nullable=False),
    sa.Column('error_count', sa.Integer(), nullable=False),
    sa.Column('loaded_at', sa.DateTime(), nullable=False),
    sa.Column('is_current', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_load_files')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_raw_load_files_file_kind'), 'raw_load_files', ['file_kind'], unique=False)
    op.create_table('raw_bike_checkouts',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('load_file_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.String(length=40), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('event_at', sa.DateTime(), nullable=False),
    sa.Column('event_type', sa.String(length=10), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.Column('loaded_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['load_file_id'], ['raw_load_files.id'], name=op.f('fk_raw_bike_checkouts_load_file_id_raw_load_files')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_bike_checkouts')),
    sa.UniqueConstraint('load_file_id', 'row_no', name='uq_raw_bike_checkouts_file_row'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_raw_bike_checkouts_event_at'), 'raw_bike_checkouts', ['event_at'], unique=False)
    op.create_index(op.f('ix_raw_bike_checkouts_event_id'), 'raw_bike_checkouts', ['event_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_checkouts_event_type'), 'raw_bike_checkouts', ['event_type'], unique=False)
    op.create_index(op.f('ix_raw_bike_checkouts_station_id'), 'raw_bike_checkouts', ['station_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_checkouts_updated_at'), 'raw_bike_checkouts', ['updated_at'], unique=False)
    op.create_table('raw_bike_returns',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('load_file_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.String(length=40), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('event_at', sa.DateTime(), nullable=False),
    sa.Column('event_type', sa.String(length=10), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.Column('loaded_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['load_file_id'], ['raw_load_files.id'], name=op.f('fk_raw_bike_returns_load_file_id_raw_load_files')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_bike_returns')),
    sa.UniqueConstraint('load_file_id', 'row_no', name='uq_raw_bike_returns_file_row'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_raw_bike_returns_event_at'), 'raw_bike_returns', ['event_at'], unique=False)
    op.create_index(op.f('ix_raw_bike_returns_event_id'), 'raw_bike_returns', ['event_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_returns_event_type'), 'raw_bike_returns', ['event_type'], unique=False)
    op.create_index(op.f('ix_raw_bike_returns_station_id'), 'raw_bike_returns', ['station_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_returns_updated_at'), 'raw_bike_returns', ['updated_at'], unique=False)
    op.create_table('raw_bike_updates',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('load_file_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.String(length=40), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('event_at', sa.DateTime(), nullable=False),
    sa.Column('event_type', sa.String(length=10), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.Column('loaded_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['load_file_id'], ['raw_load_files.id'], name=op.f('fk_raw_bike_updates_load_file_id_raw_load_files')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_bike_updates')),
    sa.UniqueConstraint('load_file_id', 'row_no', name='uq_raw_bike_updates_file_row'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_raw_bike_updates_event_at'), 'raw_bike_updates', ['event_at'], unique=False)
    op.create_index(op.f('ix_raw_bike_updates_event_id'), 'raw_bike_updates', ['event_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_updates_event_type'), 'raw_bike_updates', ['event_type'], unique=False)
    op.create_index(op.f('ix_raw_bike_updates_station_id'), 'raw_bike_updates', ['station_id'], unique=False)
    op.create_index(op.f('ix_raw_bike_updates_updated_at'), 'raw_bike_updates', ['updated_at'], unique=False)
    op.create_table('raw_load_errors',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('load_file_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=False),
    sa.Column('field', sa.String(length=50), nullable=True),
    sa.Column('raw_line', sa.Text(), nullable=False),
    sa.Column('reason', sa.String(length=300), nullable=False),
    sa.ForeignKeyConstraint(['load_file_id'], ['raw_load_files.id'], name=op.f('fk_raw_load_errors_load_file_id_raw_load_files')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_load_errors')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('raw_stations',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('load_file_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('station_name', sa.String(length=200), nullable=False),
    sa.Column('region_id', sa.String(length=50), nullable=False),
    sa.Column('region_name', sa.String(length=50), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=False),
    sa.Column('latitude', sa.Numeric(precision=10, scale=7), nullable=True),
    sa.Column('longitude', sa.Numeric(precision=10, scale=7), nullable=True),
    sa.Column('loaded_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['load_file_id'], ['raw_load_files.id'], name=op.f('fk_raw_stations_load_file_id_raw_load_files')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_raw_stations')),
    sa.UniqueConstraint('load_file_id', 'row_no', name='uq_raw_stations_file_row'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_raw_stations_loaded_at'), 'raw_stations', ['loaded_at'], unique=False)
    op.create_index(op.f('ix_raw_stations_region_id'), 'raw_stations', ['region_id'], unique=False)
    op.create_index(op.f('ix_raw_stations_station_id'), 'raw_stations', ['station_id'], unique=False)
    op.create_index(op.f('ix_raw_stations_station_name'), 'raw_stations', ['station_name'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_raw_stations_station_name'), table_name='raw_stations')
    op.drop_index(op.f('ix_raw_stations_station_id'), table_name='raw_stations')
    op.drop_index(op.f('ix_raw_stations_region_id'), table_name='raw_stations')
    op.drop_index(op.f('ix_raw_stations_loaded_at'), table_name='raw_stations')
    op.drop_table('raw_stations')
    op.drop_table('raw_load_errors')
    op.drop_index(op.f('ix_raw_bike_updates_updated_at'), table_name='raw_bike_updates')
    op.drop_index(op.f('ix_raw_bike_updates_station_id'), table_name='raw_bike_updates')
    op.drop_index(op.f('ix_raw_bike_updates_event_type'), table_name='raw_bike_updates')
    op.drop_index(op.f('ix_raw_bike_updates_event_id'), table_name='raw_bike_updates')
    op.drop_index(op.f('ix_raw_bike_updates_event_at'), table_name='raw_bike_updates')
    op.drop_table('raw_bike_updates')
    op.drop_index(op.f('ix_raw_bike_returns_updated_at'), table_name='raw_bike_returns')
    op.drop_index(op.f('ix_raw_bike_returns_station_id'), table_name='raw_bike_returns')
    op.drop_index(op.f('ix_raw_bike_returns_event_type'), table_name='raw_bike_returns')
    op.drop_index(op.f('ix_raw_bike_returns_event_id'), table_name='raw_bike_returns')
    op.drop_index(op.f('ix_raw_bike_returns_event_at'), table_name='raw_bike_returns')
    op.drop_table('raw_bike_returns')
    op.drop_index(op.f('ix_raw_bike_checkouts_updated_at'), table_name='raw_bike_checkouts')
    op.drop_index(op.f('ix_raw_bike_checkouts_station_id'), table_name='raw_bike_checkouts')
    op.drop_index(op.f('ix_raw_bike_checkouts_event_type'), table_name='raw_bike_checkouts')
    op.drop_index(op.f('ix_raw_bike_checkouts_event_id'), table_name='raw_bike_checkouts')
    op.drop_index(op.f('ix_raw_bike_checkouts_event_at'), table_name='raw_bike_checkouts')
    op.drop_table('raw_bike_checkouts')
    op.drop_index(op.f('ix_raw_load_files_file_kind'), table_name='raw_load_files')
    op.drop_table('raw_load_files')
