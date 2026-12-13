"""Merge duplicate places and prevent new ones."""
from alembic import op
import sqlalchemy as sa

revision = "dc4fe8a19172"
down_revision = "f3b17a9d2c64"
branch_labels = None
depends_on = None


def merge_duplicate_places() -> None:
    op.execute("""
        CREATE TEMP TABLE place_merge_map ON COMMIT DROP AS
        SELECT id, keep_id FROM (
            SELECT id, first_value(id) OVER duplicates AS keep_id,
                   count(*) OVER duplicates AS group_size
            FROM places
            WINDOW duplicates AS (
                PARTITION BY btrim(regexp_replace(lower(title), '[[:space:]]+', ' ', 'g')),
                             btrim(regexp_replace(lower(address), '[[:space:]]+', ' ', 'g'))
                ORDER BY (excursion_id IS NULL AND submission_position IS NULL) DESC,
                         (latitude IS NOT NULL AND longitude IS NOT NULL) DESC,
                         (photo_url <> '') DESC, id
                ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
            )
        ) groups
        WHERE group_size > 1
    """)
    op.execute("""
        UPDATE places AS keep
        SET latitude = coalesce(keep.latitude, coordinates.latitude),
            longitude = coalesce(keep.longitude, coordinates.longitude),
            description = CASE WHEN btrim(keep.description) = ''
                               THEN coalesce(info.description, keep.description)
                               ELSE keep.description END,
            photo_url = CASE
                WHEN keep.photo_url <> '' THEN keep.photo_url
                WHEN photo.image_data IS NOT NULL AND photo.photo_url = '/site-media/places/' || photo.slug
                    THEN '/site-media/places/' || keep.slug
                ELSE coalesce(photo.photo_url, '')
            END,
            image_data = CASE WHEN keep.photo_url = '' THEN coalesce(photo.image_data, keep.image_data)
                              ELSE keep.image_data END
        FROM (SELECT DISTINCT keep_id FROM place_merge_map) AS groups
        LEFT JOIN LATERAL (
            SELECT p.latitude, p.longitude FROM place_merge_map m JOIN places p ON p.id = m.id
            WHERE m.keep_id = groups.keep_id AND p.latitude IS NOT NULL AND p.longitude IS NOT NULL
            ORDER BY p.id LIMIT 1
        ) coordinates ON true
        LEFT JOIN LATERAL (
            SELECT p.description FROM place_merge_map m JOIN places p ON p.id = m.id
            WHERE m.keep_id = groups.keep_id AND btrim(p.description) <> ''
            ORDER BY p.id LIMIT 1
        ) info ON true
        LEFT JOIN LATERAL (
            SELECT p.photo_url, p.image_data, p.slug FROM place_merge_map m JOIN places p ON p.id = m.id
            WHERE m.keep_id = groups.keep_id AND p.photo_url <> ''
            ORDER BY p.id LIMIT 1
        ) photo ON true
        WHERE keep.id = groups.keep_id
    """)
    op.execute("""
        DELETE FROM route_points
        WHERE id IN (
            SELECT id FROM (
                SELECT r.id, row_number() OVER (
                    PARTITION BY r.excursion_id, m.keep_id ORDER BY r.position, r.id
                ) AS occurrence
                FROM route_points r JOIN place_merge_map m ON m.id = r.place_id
            ) points WHERE occurrence > 1
        )
    """)
    op.execute("""
        UPDATE route_points r SET place_id = m.keep_id
        FROM place_merge_map m WHERE r.place_id = m.id AND m.id <> m.keep_id
    """)
    op.execute("""
        WITH missing AS (
            SELECT DISTINCT ON (p.excursion_id, m.keep_id)
                   p.excursion_id, m.keep_id, p.submission_position, p.id
            FROM places p JOIN place_merge_map m ON m.id = p.id JOIN places keep ON keep.id = m.keep_id
            WHERE p.excursion_id IS NOT NULL AND p.excursion_id IS DISTINCT FROM keep.excursion_id
              AND NOT EXISTS (
                  SELECT 1 FROM route_points r WHERE r.excursion_id = p.excursion_id AND r.place_id = m.keep_id
              )
            ORDER BY p.excursion_id, m.keep_id, p.submission_position NULLS LAST, p.id
        )
        INSERT INTO route_points (excursion_id, place_id, position, title, description, lat, lng)
        SELECT m.excursion_id, m.keep_id,
               coalesce(last_position.position, -1) + row_number() OVER (
                   PARTITION BY m.excursion_id ORDER BY m.submission_position NULLS LAST, m.id
               ),
               keep.title, keep.description, keep.latitude, keep.longitude
        FROM missing m JOIN places keep ON keep.id = m.keep_id
        LEFT JOIN LATERAL (
            SELECT max(position) AS position FROM route_points WHERE excursion_id = m.excursion_id
        ) last_position ON true
    """)
    op.execute("DELETE FROM places p USING place_merge_map m WHERE p.id = m.id AND m.id <> m.keep_id")


def upgrade() -> None:
    op.execute("LOCK TABLE places, route_points IN SHARE ROW EXCLUSIVE MODE")
    # A shared stop from a draft can still be waiting for coordinates.
    op.alter_column("route_points", "lat", nullable=True)
    op.alter_column("route_points", "lng", nullable=True)
    merge_duplicate_places()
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
    op.execute("""
        UPDATE route_points r SET lat = p.latitude, lng = p.longitude
        FROM places p WHERE r.place_id = p.id AND r.lat IS NULL AND p.latitude IS NOT NULL
    """)
    op.alter_column("route_points", "lat", nullable=False)
    op.alter_column("route_points", "lng", nullable=False)
