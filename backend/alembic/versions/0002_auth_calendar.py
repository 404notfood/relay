from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("posts", sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("posts", sa.Column("image_url", sa.String(2048), nullable=True))
    op.create_table("admins", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("username", sa.String(80), nullable=False, unique=True), sa.Column("password_hash", sa.String(256), nullable=False))
    op.create_table("login_sessions", sa.Column("token_hash", sa.String(64), primary_key=True), sa.Column("csrf_hash", sa.String(64), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))

def downgrade():
    op.drop_table("login_sessions")
    op.drop_table("admins")
    op.drop_column("posts", "image_url")
    op.drop_column("posts", "publish_at")
