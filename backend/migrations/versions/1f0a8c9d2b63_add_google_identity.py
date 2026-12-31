"""Add a unique Google identity for optional sign-in."""
from alembic import op
import sqlalchemy as sa


revision = "1f0a8c9d2b63"
down_revision = "b851f3a24d01"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("google_sub", sa.String(length=255), nullable=True))
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])


def downgrade():
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    op.drop_column("users", "google_sub")
