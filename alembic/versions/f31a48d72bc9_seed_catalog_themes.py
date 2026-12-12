"""Seed themes for excursions already imported into the site catalog."""

from alembic import op

revision = "f31a48d72bc9"
down_revision = "a6c3e80c519d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        WITH catalog_themes AS (
            SELECT e.id AS excursion_id, mapping.theme_slug, mapping.name
            FROM (VALUES
                ('spiritual-tours', 'spiritual-places', 'Духовные места'),
                ('animal-tours', 'animals', 'Животные'),
                ('culture-tours', 'culture', 'Культура')
            ) AS mapping(excursion_slug, theme_slug, name)
            JOIN public.excursions e ON e.slug = mapping.excursion_slug
        ),
        created_themes AS (
            INSERT INTO public.themes (slug, name)
            SELECT theme_slug, name FROM catalog_themes
            ON CONFLICT DO NOTHING
            RETURNING id, slug, name
        ),
        available_themes AS (
            SELECT id, slug, name FROM created_themes
            UNION ALL
            SELECT id, slug, name FROM public.themes
        )
        INSERT INTO public.excursion_themes (excursion_id, theme_id)
        SELECT catalog.excursion_id, theme.id
        FROM catalog_themes catalog
        JOIN LATERAL (
            SELECT id
            FROM available_themes
            WHERE slug = catalog.theme_slug OR name = catalog.name
            ORDER BY (slug = catalog.theme_slug) DESC, id
            LIMIT 1
        ) theme ON TRUE
        ON CONFLICT DO NOTHING;
    """)


def downgrade() -> None:
    # Existing themes and links cannot be distinguished from newly inserted ones.
    pass
