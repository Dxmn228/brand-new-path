"""Distinguish rejected applications from unpublished excursions."""

import sqlalchemy as sa
from alembic import op

revision = "f8431924ce71"
down_revision = "f31a48d72bc9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("excursions", sa.Column("rejection_reason", sa.String(1000)))
    op.execute("ALTER TABLE excursions DROP CONSTRAINT IF EXISTS excursions_status_check")
    op.create_check_constraint(
        "excursions_status_check", "excursions",
        "status IN ('draft', 'published', 'unpublished', 'rejected')",
    )
    op.create_check_constraint(
        "excursions_rejection_reason_check", "excursions",
        "(status = 'rejected' AND rejection_reason IS NOT NULL AND btrim(rejection_reason) <> '')"
        " OR (status <> 'rejected' AND rejection_reason IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("excursions_rejection_reason_check", "excursions")
    op.execute("UPDATE excursions SET status = 'draft' WHERE status = 'rejected'")
    op.drop_constraint("excursions_status_check", "excursions")
    op.create_check_constraint(
        "excursions_status_check", "excursions",
        "status IN ('draft', 'published', 'unpublished')",
    )
    op.drop_column("excursions", "rejection_reason")
