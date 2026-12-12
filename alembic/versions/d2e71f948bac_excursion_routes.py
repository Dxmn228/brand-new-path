"""Store OpenStreetMap routes and allow pending places without coordinates."""
import sqlalchemy as sa
from alembic import op

revision = "d2e71f948bac"
down_revision = "f8431924ce71"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("excursions", sa.Column("route_url", sa.String(2048)))
    op.add_column("places", sa.Column("submission_position", sa.SmallInteger()))
    for column in ("latitude", "longitude"):
        op.alter_column("places", column, nullable=True)
    op.create_check_constraint(
        "ck_place_coordinate_pair", "places", "(latitude IS NULL) = (longitude IS NULL)"
    )


def downgrade() -> None:
    # Pending places must be geocoded first. Never substitute fictitious coordinates.
    for column in ("latitude", "longitude"):
        op.alter_column("places", column, nullable=False)
    op.drop_constraint("ck_place_coordinate_pair", "places", type_="check")
    op.drop_column("places", "submission_position")
    op.drop_column("excursions", "route_url")
