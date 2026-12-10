"""Align the existing PostgreSQL catalog schema with the ORM models."""


import sqlalchemy as sa
from alembic import op



revision = "a6c3e80c519d"
down_revision = "b1a2eed56aa4"
branch_labels = None
depends_on = None



def _timestamps(table: str) -> None:
    for name in ("created_at", "updated_at"):
        op.add_column(
            table,
            sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )



def upgrade() -> None:
    op.add_column("excursions", sa.Column("program", sa.Text()))
    op.add_column(
        "excursions", sa.Column("status", sa.String(12), nullable=False, server_default="draft")
    )
    op.add_column("excursions", sa.Column("published_at", sa.DateTime(timezone=True)))
    _timestamps("excursions")
    op.add_column(
        "excursion_photos", sa.Column("position", sa.SmallInteger(), nullable=False, server_default="0")
    )
    op.add_column(
         "excursion_photos", sa.Column("is_cover", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column(
         "guides", sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    _timestamps("guides")
     op.add_column(
        "organizations", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
    )
     op.add_column("organizations", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("themes", sa.Column("slug", sa.String(80)))
    op.execute("UPDATE themes SET slug = 'theme-' || id")
    op.alter_column("themes", "slug", nullable=False)
    op.create_index("ix_themes_slug", "themes", ["slug"], unique=True)



def downgrade() -> None:
    op.drop_index("ix_themes_slug", table_name="themes")
    op.drop_column("themes", "slug")
    for table, columns in (
        ("organizations", ("deleted_at", "is_active")),
        ("guides", ("updated_at", "created_at", "is_published")),
         ("excursion_photos", ("is_cover", "position")),
         ("excursions", ("updated_at", "created_at", "published_at", "status", "program")),
     ):
         for column in columns:
         op.drop_column(table, column)