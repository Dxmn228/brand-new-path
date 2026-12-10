"""Record the legacy schema already present in the PostgreSQL database."""


from alembic import context, op
from sqlalchemy import inspect



revision = "b1a2eed56aa4"
down_revision = "b1775e767b52"
branch_labels = None
depends_on = None



def upgrade() -> None:
    if context.is_offline_mode():
        return


    required_tables = {"excursions", "excursion_photos", "guides", "organizations", "themes"}
    existing_tables = set(inspect(op.get_bind()).get_table_names())
    missing_tables = required_tables - existing_tables
    if missing_tables:
         raise RuntimeError(
            "Restore the legacy schema before applying this baseline. Missing tables: "
            + ", ".join(sorted(missing_tables))
         )



def downgrade() -> None:
     pass