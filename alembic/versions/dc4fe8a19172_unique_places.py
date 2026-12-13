"""Prevent duplicate places by normalized title and address."""
from alembic import op
import sqlalchemy as sa

revision = "dc4fe8a19172"
down_revision = "f3b17a9d2c64"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_places_normalized_title_address",
        "places",
        [
            sa.text("btrim(regexp_replace(lower(title), '[[:space:]]+', ' ', 'g'))"),
            sa.text("btrim(regexp_replace(lower(address), '[[:space:]]+', ' ', 'g'))"),
        ],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_places_normalized_title_address", table_name="places")
