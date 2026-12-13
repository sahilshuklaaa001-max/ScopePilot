"""Create project and immutable snapshot tables.

Revision ID: 0001_projects
"""
from alembic import op
import sqlalchemy as sa

revision = '0001_projects'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('projects', sa.Column('id', sa.String(36), primary_key=True), sa.Column('owner_digest', sa.String(64), nullable=False), sa.Column('original_request', sa.String(), nullable=False), sa.Column('is_demo', sa.Boolean(), nullable=False), sa.Column('current_version', sa.Integer(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('project_versions', sa.Column('id', sa.String(36), primary_key=True), sa.Column('project_id', sa.String(36), sa.ForeignKey('projects.id'), nullable=False), sa.Column('number', sa.Integer(), nullable=False), sa.Column('snapshot', sa.JSON(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint('project_id', 'number'))
    op.create_index('ix_project_versions_project_id', 'project_versions', ['project_id'])


def downgrade():
    op.drop_index('ix_project_versions_project_id', table_name='project_versions')
    op.drop_table('project_versions')
    op.drop_table('projects')
