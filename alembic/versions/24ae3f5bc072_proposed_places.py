"""Keep proposed places outside the catalog uniqueness index until publication."""

import sqlalchemy as sa
from alembic import op


revision = "24ae3f5bc072"
down_revision = "dc4fe8a19172"
branch_labels = None
depends_on = None

INDEX_NAME = "uq_places_normalized_title_address"
NORMALIZED_FIELDS = [
    sa.text("btrim(regexp_replace(lower(title), '[[:space:]]+', ' ', 'g'))"),
    sa.text("btrim(regexp_replace(lower(address), '[[:space:]]+', ' ', 'g'))"),
]


def upgrade() -> None:
    op.add_column("places", sa.Column("is_proposed", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("""
        UPDATE places AS place
        SET is_proposed = true
        FROM excursions AS excursion
        WHERE excursion.id = place.excursion_id
          AND excursion.published_at IS NULL
          AND excursion.status IN ('draft', 'rejected')
          AND place.submission_position IS NOT NULL
    """)
    op.drop_index(INDEX_NAME, table_name="places")
    op.create_index(
        INDEX_NAME, "places", NORMALIZED_FIELDS, unique=True,
        postgresql_where=sa.text("is_proposed IS FALSE"),
    )


def downgrade() -> None:
    op.drop_index(INDEX_NAME, table_name="places")
    op.create_index(INDEX_NAME, "places", NORMALIZED_FIELDS, unique=True)
    op.drop_column("places", "is_proposed")
