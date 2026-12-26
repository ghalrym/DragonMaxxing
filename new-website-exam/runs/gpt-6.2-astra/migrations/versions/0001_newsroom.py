"""Create articles, reader and administrator accounts, and scoped credentials."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("articles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("seed_key", sa.String(128), unique=True),
        sa.Column("slug", sa.String(256), unique=True, nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("author", sa.String(200), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("image_alt", sa.Text(), nullable=False),
        sa.Column("is_premium", sa.Boolean(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_articles_category", "articles", ["category"])
    op.create_index("ix_articles_published_at", "articles", ["published_at"])
    op.create_table("users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(128), unique=True, nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False))
    op.create_index("only_one_admin", "users", ["is_admin"], unique=True,
                    postgresql_where=sa.text("is_admin"), sqlite_where=sa.text("is_admin"))
    op.create_table("credentials",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)))
    op.create_index("ix_credentials_user_id", "credentials", ["user_id"])


def downgrade():
    op.drop_table("credentials")
    op.drop_table("users")
    op.drop_table("articles")
