-- Apply as the table owner on the database used by the backend.
BEGIN;

ALTER TABLE public.bookings
    ADD COLUMN IF NOT EXISTS order_type varchar(10) NOT NULL DEFAULT 'quick',
    ADD COLUMN IF NOT EXISTS checkout_id uuid;

CREATE UNIQUE INDEX IF NOT EXISTS bookings_checkout_session_key
    ON public.bookings (user_id, checkout_id, session_id)
    WHERE checkout_id IS NOT NULL;

GRANT SELECT, INSERT ON public.bookings TO brand_new_path_user;
GRANT SELECT, UPDATE (status) ON public.excursion_sessions TO brand_new_path_user;
GRANT INSERT (excursion_id, starts_at, seats_total, status), UPDATE (starts_at, seats_total)
    ON public.excursion_sessions TO brand_new_path_user;
GRANT UPDATE (status, payment_status, cancelled_at) ON public.bookings TO brand_new_path_user;

DO $$
DECLARE
    table_name text;
    sequence_name regclass;
BEGIN
    FOREACH table_name IN ARRAY ARRAY['public.bookings', 'public.excursion_sessions']
    LOOP
        sequence_name := pg_get_serial_sequence(table_name, 'id');
        IF sequence_name IS NOT NULL THEN
            EXECUTE format('GRANT USAGE ON SEQUENCE %s TO %I', sequence_name, 'brand_new_path_user');
        END IF;
    END LOOP;
END;
$$;

DROP FUNCTION IF EXISTS public.delete_finished_empty_sessions();

COMMIT;
