from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("posts", sa.Column("image_id", sa.String(32), nullable=True))
    op.create_table("social_accounts", sa.Column("provider", sa.String(32), primary_key=True), sa.Column("member_id", sa.String(255), nullable=False), sa.Column("display_name", sa.String(255), nullable=False), sa.Column("encrypted_token", sa.Text(), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("oauth_attempts", sa.Column("state_hash", sa.String(64), primary_key=True), sa.Column("browser_hash", sa.String(64), nullable=False), sa.Column("session_hash", sa.String(64), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("image_assets", sa.Column("id", sa.String(32), primary_key=True), sa.Column("mime_type", sa.String(32), nullable=False), sa.Column("linkedin_urn", sa.String(255), nullable=True), sa.Column("linkedin_owner", sa.String(255), nullable=True), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))

def downgrade():
    op.drop_table("image_assets")
    op.drop_table("oauth_attempts")
    op.drop_table("social_accounts")
    op.drop_column("posts", "image_id")
