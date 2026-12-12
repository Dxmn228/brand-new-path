"""Store uploaded place photos in PostgreSQL."""
import sqlalchemy as sa
from alembic import op

revision = "a27f49b5c306"
down_revision = "d2e71f948bac"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("places", sa.Column("image_data", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.execute("UPDATE places SET photo_url = '' WHERE image_data IS NOT NULL")
    op.drop_column("places", "image_data")
