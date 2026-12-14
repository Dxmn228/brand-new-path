"""Allow administrators to record why an excursion was unpublished."""

from alembic import op

revision = "71ec80b9df34"
down_revision = "24ae3f5bc072"
branch_labels = None
depends_on = None

CONSTRAINT = "excursions_rejection_reason_check"


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "excursions", type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        "excursions",
        "(status <> 'rejected' OR rejection_reason IS NOT NULL)"
        " AND (rejection_reason IS NULL OR"
        " (status IN ('rejected', 'unpublished') AND btrim(rejection_reason) <> ''))",
    )


def downgrade() -> None:
    op.execute("UPDATE excursions SET rejection_reason = NULL WHERE status = 'unpublished'")
    op.drop_constraint(CONSTRAINT, "excursions", type_="check")
    op.create_check_constraint(
        CONSTRAINT,
        "excursions",
        "(status = 'rejected' AND rejection_reason IS NOT NULL AND btrim(rejection_reason) <> '')"
        " OR (status <> 'rejected' AND rejection_reason IS NULL)",
    )
