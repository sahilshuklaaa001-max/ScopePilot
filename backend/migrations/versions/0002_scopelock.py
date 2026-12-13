"""Add restricted review links, actions and approved baselines."""
from alembic import op
import sqlalchemy as sa

revision = '0002_scopelock'
down_revision = '0001_projects'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('review_links', sa.Column('id', sa.String(36), primary_key=True), sa.Column('project_id', sa.String(36), sa.ForeignKey('projects.id'), nullable=False), sa.Column('version_id', sa.String(36), sa.ForeignKey('project_versions.id'), nullable=False), sa.Column('token_digest', sa.String(64), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False), sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index('ix_review_links_project_id', 'review_links', ['project_id'])
    op.create_table('review_actions', sa.Column('id', sa.String(36), primary_key=True), sa.Column('link_id', sa.String(36), sa.ForeignKey('review_links.id'), nullable=False), sa.Column('requirement_id', sa.String(128), nullable=False), sa.Column('action', sa.String(16), nullable=False), sa.Column('comment', sa.String(4000), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint('link_id', 'requirement_id'))
    op.create_index('ix_review_actions_link_id', 'review_actions', ['link_id'])
    op.create_table('approved_baselines', sa.Column('id', sa.String(36), primary_key=True), sa.Column('project_id', sa.String(36), sa.ForeignKey('projects.id'), nullable=False), sa.Column('version_id', sa.String(36), sa.ForeignKey('project_versions.id'), nullable=False), sa.Column('review_link_id', sa.String(36), sa.ForeignKey('review_links.id'), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint('project_id', 'version_id'))
    op.create_index('ix_approved_baselines_project_id', 'approved_baselines', ['project_id'])


def downgrade():
    op.drop_table('approved_baselines')
    op.drop_table('review_actions')
    op.drop_table('review_links')
