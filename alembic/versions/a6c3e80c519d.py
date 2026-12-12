"""Align the existing PostgreSQL catalog schema with the ORM models."""


import sqlalchemy as sa
from alembic import context, op


revision = "a6c3e80c519d"
down_revision = "b1a2eed56aa4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQL imports can already include some or all of these catalog fields.
    inspector = None if context.is_offline_mode() else sa.inspect(op.get_bind())

    def add_missing(table, *columns):
        existing = {c["name"]: c for c in inspector.get_columns(table)} if inspector else {}
        for column in columns:
            if column.name not in existing:
                op.add_column(table, column)
        return existing

    def timestamps():
        return [
            sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
            for name in ("created_at", "updated_at")
        ]

    add_missing(
        "excursions",
        sa.Column("program", sa.Text()),
        sa.Column("status", sa.String(12), nullable=False, server_default="draft"),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        *timestamps(),
    )
    add_missing(
        "excursion_photos",
        sa.Column("position", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("is_cover", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    add_missing(
        "guides",
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
        *timestamps(),
    )
    add_missing(
        "organizations",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
    )
    themes = add_missing("themes", sa.Column("slug", sa.String(80)))
    if "slug" not in themes or themes["slug"]["nullable"]:
        op.execute("UPDATE themes SET slug = 'theme-' || id WHERE slug IS NULL")
        op.alter_column("themes", "slug", nullable=False)
    if not inspector or not any(
        index["name"] == "ix_themes_slug" for index in inspector.get_indexes("themes")
    ):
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
