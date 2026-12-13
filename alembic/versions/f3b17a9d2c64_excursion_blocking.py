"""Store administrative blocking separately from publication status."""
import sqlalchemy as sa
from alembic import op

revision = "f3b17a9d2c64"
down_revision = "a27f49b5c306"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "excursions", sa.Column("is_blocked", sa.Boolean(), server_default=sa.false(), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("excursions", "is_blocked")
