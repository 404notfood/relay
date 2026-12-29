from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("publication_attempts",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("post_id",sa.Integer(),nullable=False),sa.Column("mode",sa.String(16),nullable=False),sa.Column("outcome",sa.String(24),nullable=False),sa.Column("started_at",sa.DateTime(timezone=True),nullable=False),sa.Column("finished_at",sa.DateTime(timezone=True),nullable=True),sa.Column("error",sa.String(500),nullable=True),sa.Column("remote_id",sa.String(255),nullable=True))
    op.create_index("ix_publication_attempts_post_id","publication_attempts",["post_id"])

def downgrade():
    op.drop_index("ix_publication_attempts_post_id",table_name="publication_attempts")
    op.drop_table("publication_attempts")
