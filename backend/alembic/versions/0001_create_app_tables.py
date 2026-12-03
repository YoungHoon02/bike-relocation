"""create app tables

Revision ID: 0001
Revises: 
Create Date: 2026-12-03 13:51:28.233716

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('roles',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('level', mysql.TINYINT(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_roles')),
    sa.UniqueConstraint('code', name=op.f('uq_roles_code')),
    sa.UniqueConstraint('level', name=op.f('uq_roles_level')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('users',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('login_id', sa.String(length=30), nullable=False),
    sa.Column('display_name', sa.String(length=50), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('phone', sa.String(length=11), nullable=True),
    sa.Column('password', sa.String(length=128), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('signup_source', sa.String(length=10), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], name=op.f('fk_users_role_id_roles')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
    sa.UniqueConstraint('email', name=op.f('uq_users_email')),
    sa.UniqueConstraint('login_id', name=op.f('uq_users_login_id')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('favorites',
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_favorites_user_id_users')),
    sa.PrimaryKeyConstraint('user_id', 'station_id', name=op.f('pk_favorites')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('inspection_requests',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('station_name', sa.String(length=200), nullable=False),
    sa.Column('period_start', sa.DateTime(), nullable=False),
    sa.Column('period_end', sa.DateTime(), nullable=False),
    sa.Column('net_outflow_count', sa.Integer(), nullable=True),
    sa.Column('reason', sa.String(length=1000), nullable=False),
    sa.Column('requester_id', sa.BigInteger(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('relocation_qty', sa.Integer(), nullable=True),
    sa.Column('result_note', sa.String(length=1000), nullable=True),
    sa.Column('handled_by', sa.BigInteger(), nullable=True),
    sa.Column('handled_at', sa.DateTime(), nullable=True),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['handled_by'], ['users.id'], name=op.f('fk_inspection_requests_handled_by_users')),
    sa.ForeignKeyConstraint(['requester_id'], ['users.id'], name=op.f('fk_inspection_requests_requester_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_inspection_requests')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_inspection_requests_requester_id'), 'inspection_requests', ['requester_id'], unique=False)
    op.create_index(op.f('ix_inspection_requests_station_id'), 'inspection_requests', ['station_id'], unique=False)
    op.create_index(op.f('ix_inspection_requests_status'), 'inspection_requests', ['status'], unique=False)
    op.create_table('member_logs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('actor_user_id', sa.BigInteger(), nullable=False),
    sa.Column('target_user_id', sa.BigInteger(), nullable=False),
    sa.Column('action', sa.String(length=20), nullable=False),
    sa.Column('detail', sa.String(length=500), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], name=op.f('fk_member_logs_actor_user_id_users')),
    sa.ForeignKeyConstraint(['target_user_id'], ['users.id'], name=op.f('fk_member_logs_target_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_member_logs')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('menus',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('code', sa.String(length=30), nullable=False),
    sa.Column('area', sa.String(length=10), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('path', sa.String(length=100), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('updated_by', sa.BigInteger(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_menus_updated_by_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_menus')),
    sa.UniqueConstraint('code', name=op.f('uq_menus_code')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('result_uploads',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('result_type', sa.String(length=30), nullable=False),
    sa.Column('pin_name', sa.String(length=50), nullable=False),
    sa.Column('original_filename', sa.String(length=255), nullable=False),
    sa.Column('stored_path', sa.String(length=500), nullable=True),
    sa.Column('period_start', sa.DateTime(), nullable=True),
    sa.Column('period_end', sa.DateTime(), nullable=True),
    sa.Column('uploaded_at', sa.DateTime(), nullable=False),
    sa.Column('exported_at', sa.DateTime(), nullable=True),
    sa.Column('uploader_id', sa.BigInteger(), nullable=False),
    sa.Column('row_count', sa.Integer(), nullable=True),
    sa.Column('error_count', sa.Integer(), nullable=False),
    sa.Column('content_hash', sa.CHAR(length=64), nullable=True),
    sa.Column('status', sa.String(length=15), nullable=False),
    sa.Column('file_deleted_at', sa.DateTime(), nullable=True),
    sa.Column('message', sa.String(length=500), nullable=True),
    sa.ForeignKeyConstraint(['uploader_id'], ['users.id'], name=op.f('fk_result_uploads_uploader_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_result_uploads')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_result_uploads_status'), 'result_uploads', ['status'], unique=False)
    op.create_table('saved_filters',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('filter_json', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_saved_filters_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_saved_filters')),
    sa.UniqueConstraint('user_id', 'name', name='uq_saved_filters_user_id_name'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('sessions',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('revoked_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_sessions_user_id_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sessions')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_sessions_token_hash')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_sessions_expires_at'), 'sessions', ['expires_at'], unique=False)
    op.create_table('delegations',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('delegate_user_id', sa.BigInteger(), nullable=False),
    sa.Column('target_role_id', sa.Integer(), nullable=False),
    sa.Column('menu_id', sa.Integer(), nullable=False),
    sa.Column('scope_type', sa.String(length=10), nullable=False),
    sa.Column('action', sa.String(length=10), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_by', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_by', sa.BigInteger(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_delegations_created_by_users')),
    sa.ForeignKeyConstraint(['delegate_user_id'], ['users.id'], name=op.f('fk_delegations_delegate_user_id_users')),
    sa.ForeignKeyConstraint(['menu_id'], ['menus.id'], name=op.f('fk_delegations_menu_id_menus')),
    sa.ForeignKeyConstraint(['target_role_id'], ['roles.id'], name=op.f('fk_delegations_target_role_id_roles')),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_delegations_updated_by_users')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_delegations')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_delegations_delegate_user_id'), 'delegations', ['delegate_user_id'], unique=False)
    op.create_table('inspection_request_logs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('request_id', sa.BigInteger(), nullable=False),
    sa.Column('from_status', sa.String(length=10), nullable=True),
    sa.Column('to_status', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=1000), nullable=True),
    sa.Column('relocation_qty', sa.Integer(), nullable=True),
    sa.Column('actor_user_id', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], name=op.f('fk_inspection_request_logs_actor_user_id_users')),
    sa.ForeignKeyConstraint(['request_id'], ['inspection_requests.id'], name=op.f('fk_inspection_request_logs_request_id_inspection_requests')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_inspection_request_logs')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_inspection_request_logs_request_id'), 'inspection_request_logs', ['request_id'], unique=False)
    op.create_table('permission_logs',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('actor_user_id', sa.BigInteger(), nullable=False),
    sa.Column('log_type', sa.String(length=12), nullable=False),
    sa.Column('target_role_id', sa.Integer(), nullable=True),
    sa.Column('menu_id', sa.Integer(), nullable=True),
    sa.Column('action', sa.String(length=10), nullable=True),
    sa.Column('change_type', sa.String(length=10), nullable=False),
    sa.Column('detail', sa.String(length=500), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], name=op.f('fk_permission_logs_actor_user_id_users')),
    sa.ForeignKeyConstraint(['menu_id'], ['menus.id'], name=op.f('fk_permission_logs_menu_id_menus')),
    sa.ForeignKeyConstraint(['target_role_id'], ['roles.id'], name=op.f('fk_permission_logs_target_role_id_roles')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_permission_logs')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_permission_logs_created_at'), 'permission_logs', ['created_at'], unique=False)
    op.create_index(op.f('ix_permission_logs_log_type'), 'permission_logs', ['log_type'], unique=False)
    op.create_table('result_current',
    sa.Column('result_type', sa.String(length=30), nullable=False),
    sa.Column('pin_name', sa.String(length=50), nullable=False),
    sa.Column('period_start', sa.DateTime(), nullable=False),
    sa.Column('period_end', sa.DateTime(), nullable=False),
    sa.Column('current_upload_id', sa.BigInteger(), nullable=False),
    sa.Column('data_upload_id', sa.BigInteger(), nullable=False),
    sa.Column('content_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['current_upload_id'], ['result_uploads.id'], name=op.f('fk_result_current_current_upload_id_result_uploads')),
    sa.ForeignKeyConstraint(['data_upload_id'], ['result_uploads.id'], name=op.f('fk_result_current_data_upload_id_result_uploads')),
    sa.PrimaryKeyConstraint('result_type', 'pin_name', 'period_start', 'period_end', name=op.f('pk_result_current')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('result_upload_errors',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('upload_id', sa.BigInteger(), nullable=False),
    sa.Column('row_no', sa.Integer(), nullable=True),
    sa.Column('field', sa.String(length=50), nullable=True),
    sa.Column('code', sa.String(length=40), nullable=False),
    sa.Column('message', sa.String(length=300), nullable=False),
    sa.ForeignKeyConstraint(['upload_id'], ['result_uploads.id'], name=op.f('fk_result_upload_errors_upload_id_result_uploads')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_result_upload_errors')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_result_upload_errors_upload_id'), 'result_upload_errors', ['upload_id'], unique=False)
    op.create_table('role_permissions',
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('menu_id', sa.Integer(), nullable=False),
    sa.Column('action', sa.String(length=10), nullable=False),
    sa.Column('granted', sa.Boolean(), nullable=False),
    sa.Column('updated_by', sa.BigInteger(), nullable=True),
    sa.Column('updated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['menu_id'], ['menus.id'], name=op.f('fk_role_permissions_menu_id_menus')),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], name=op.f('fk_role_permissions_role_id_roles')),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], name=op.f('fk_role_permissions_updated_by_users')),
    sa.PrimaryKeyConstraint('role_id', 'menu_id', 'action', name=op.f('pk_role_permissions')),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_table('station_hourly_rows',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('result_type', sa.String(length=30), nullable=False),
    sa.Column('pin_name', sa.String(length=50), nullable=False),
    sa.Column('period_start', sa.DateTime(), nullable=False),
    sa.Column('period_end', sa.DateTime(), nullable=False),
    sa.Column('station_id', sa.String(length=10), nullable=False),
    sa.Column('hour_start', sa.DateTime(), nullable=False),
    sa.Column('region_id', sa.String(length=50), nullable=False),
    sa.Column('region_name', sa.String(length=50), nullable=False),
    sa.Column('station_name', sa.String(length=200), nullable=False),
    sa.Column('checkout_count', sa.Integer(), nullable=False),
    sa.Column('return_count', sa.Integer(), nullable=False),
    sa.Column('net_outflow_count', sa.Integer(), nullable=False),
    sa.Column('capacity', sa.Integer(), nullable=False),
    sa.Column('source_upload_id', sa.BigInteger(), nullable=False),
    sa.ForeignKeyConstraint(['source_upload_id'], ['result_uploads.id'], name=op.f('fk_station_hourly_rows_source_upload_id_result_uploads')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_station_hourly_rows')),
    sa.UniqueConstraint('result_type', 'pin_name', 'period_start', 'period_end', 'station_id', 'hour_start', name='uq_station_hourly_rows_key'),
    mysql_charset='utf8mb4',
    mysql_collate='utf8mb4_unicode_ci',
    mysql_engine='InnoDB'
    )
    op.create_index(op.f('ix_station_hourly_rows_period_start'), 'station_hourly_rows', ['period_start'], unique=False)
    op.create_index(op.f('ix_station_hourly_rows_region_id'), 'station_hourly_rows', ['region_id'], unique=False)
    op.create_index(op.f('ix_station_hourly_rows_station_id'), 'station_hourly_rows', ['station_id'], unique=False)


def downgrade() -> None:
    op.drop_table('station_hourly_rows')
    op.drop_table('role_permissions')
    op.drop_table('result_upload_errors')
    op.drop_table('result_current')
    op.drop_table('permission_logs')
    op.drop_table('inspection_request_logs')
    op.drop_table('delegations')
    op.drop_table('sessions')
    op.drop_table('saved_filters')
    op.drop_table('result_uploads')
    op.drop_table('menus')
    op.drop_table('member_logs')
    op.drop_table('inspection_requests')
    op.drop_table('favorites')
    op.drop_table('users')
    op.drop_table('roles')
