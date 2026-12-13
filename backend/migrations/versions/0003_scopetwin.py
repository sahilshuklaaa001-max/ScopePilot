"""Add isolated what-if scenarios."""
from alembic import op
import sqlalchemy as sa

revision = '0003_scopetwin'
down_revision = '0002_scopelock'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('scenarios', sa.Column('id', sa.String(36), primary_key=True), sa.Column('project_id', sa.String(36), sa.ForeignKey('projects.id'), nullable=False), sa.Column('base_version_id', sa.String(36), sa.ForeignKey('project_versions.id'), nullable=False), sa.Column('name', sa.String(160), nullable=False), sa.Column('assumptions', sa.JSON(), nullable=False), sa.Column('graph', sa.JSON(), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_scenarios_project_id', 'scenarios', ['project_id'])


def downgrade():
    op.drop_table('scenarios')
