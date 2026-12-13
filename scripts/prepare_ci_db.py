"""Install the schema expected by the legacy Alembic baseline in CI."""
import re
from pathlib import Path

from sqlalchemy import create_engine, inspect

from app.core.config import settings

ROOT = Path(__file__).resolve().parents[1]


def baseline_ddl() -> str:
    dump = (ROOT / "brand-new-path(10.12.26).sql").read_text(encoding="utf-8-sig")
    # The export from PostgreSQL 18 repeats column-level NOT NULL constraints
    # as named table constraints. PostgreSQL 17 understands the former.
    portable = re.sub(
        r'(?im)^[ \t]*CONSTRAINT\s+\w+_not_null\s+NOT NULL\s+(?:"[^"]+"|\w+),?[ \t]*\r?\n',
        "",
        dump,
    )
    return re.sub(r",\s*(?=\);)", "\n", portable)


def main() -> None:
    engine = create_engine(settings.DATABASE_URL_sync, hide_parameters=True)
    try:
        with engine.begin() as conn:
            conn = conn.execution_options(no_parameters=True)
            if inspect(conn).get_table_names(schema="public"):
                raise RuntimeError("The CI baseline requires an empty database.")
            conn.exec_driver_sql(baseline_ddl())
            conn.exec_driver_sql("""
                ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin boolean NOT NULL DEFAULT false;
                DO $$ BEGIN
                    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'brand_new_path_user') THEN
                        CREATE ROLE brand_new_path_user NOLOGIN;
                    END IF;
                END $$;
            """)
            for name in ("admin-schema-update.sql", "booking-checkout-update.sql"):
                patch = (ROOT / name).read_text(encoding="utf-8-sig")
                conn.exec_driver_sql(re.sub(r"(?m)^(?:BEGIN|COMMIT);\s*$", "", patch))
            conn.exec_driver_sql("""
                ALTER TABLE excursions
                    ADD COLUMN IF NOT EXISTS slug varchar(100) UNIQUE,
                    ADD COLUMN IF NOT EXISTS travel_mode varchar(4) NOT NULL DEFAULT 'foot';
                ALTER TABLE route_points
                    ADD COLUMN IF NOT EXISTS place_id bigint REFERENCES places(id) ON DELETE SET NULL;
                ALTER TABLE guides
                    ADD COLUMN IF NOT EXISTS image_data bytea,
                    ADD COLUMN IF NOT EXISTS image_content_type varchar(32);
                ALTER TABLE excursion_photos
                    ADD COLUMN IF NOT EXISTS image_data bytea,
                    ADD COLUMN IF NOT EXISTS image_content_type varchar(32);
            """)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
