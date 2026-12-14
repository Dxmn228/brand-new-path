"""Grant the additional permissions for managing guides and excursions."""

from alembic import op

revision = "32c97b43f012"
down_revision = "71ec80b9df34"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'brand_new_path_user') THEN
                GRANT UPDATE (experience_years, photo_url, image_data, image_content_type)
                    ON public.guides TO brand_new_path_user;
                GRANT DELETE ON public.guides, public.excursions, public.excursion_photos
                    TO brand_new_path_user;
            END IF;
        END;
        $$;
    """)


def downgrade() -> None:
    # Keep grants that may have already been assigned manually before this revision.
    pass
