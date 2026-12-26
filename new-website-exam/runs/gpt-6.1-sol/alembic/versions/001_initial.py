"""Create the newsroom schema."""
from alembic import op
import sqlalchemy as sa
revision = '001'
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('users', sa.Column('id', sa.Integer, primary_key=True), sa.Column('username', sa.String(80), unique=True, nullable=False), sa.Column('password_hash', sa.String(255), nullable=False), sa.Column('is_admin', sa.Boolean, nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('one_admin_only', 'users', ['is_admin'], unique=True, postgresql_where=sa.text('is_admin = true'), sqlite_where=sa.text('is_admin = 1'))
    op.create_table('credentials', sa.Column('id', sa.Integer, primary_key=True), sa.Column('user_id', sa.Integer, sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False), sa.Column('digest', sa.String(64), unique=True, nullable=False), sa.Column('label', sa.String(100), nullable=False), sa.Column('kind', sa.String(20), nullable=False), sa.Column('expires_at', sa.DateTime(timezone=True)), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('articles', sa.Column('id', sa.Integer, primary_key=True), sa.Column('slug', sa.String(180), unique=True, nullable=False), sa.Column('title', sa.String(300), nullable=False), sa.Column('summary', sa.Text, nullable=False), sa.Column('body', sa.Text, nullable=False), sa.Column('author', sa.String(100), nullable=False), sa.Column('category', sa.String(80), nullable=False), sa.Column('image', sa.String(300), nullable=False), sa.Column('image_alt', sa.String(300), nullable=False), sa.Column('premium', sa.Boolean, nullable=False), sa.Column('published', sa.Boolean, nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False), sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_articles_category', 'articles', ['category'])

def downgrade():
    op.drop_table('articles')
    op.drop_table('credentials')
    op.drop_table('users')
