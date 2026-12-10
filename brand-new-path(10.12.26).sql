CREATE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- public.excursion_plan_templates определение

-- Drop table

-- DROP TABLE public.excursion_plan_templates;

CREATE TABLE public.excursion_plan_templates (
	id int4 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 2147483647 START 1 CACHE 1 NO CYCLE) NOT NULL,
	title varchar(200) NOT NULL,
	description text NULL,
	duration_minutes int4 NULL,
	steps jsonb DEFAULT '[]'::jsonb NOT NULL,
	is_active bool DEFAULT true NOT NULL,
	CONSTRAINT excursion_plan_templates_duration_minutes_check CHECK ((duration_minutes > 0)),
	CONSTRAINT excursion_plan_templates_id_not_null NOT NULL id,
	CONSTRAINT excursion_plan_templates_is_active_not_null NOT NULL is_active,
	CONSTRAINT excursion_plan_templates_pkey PRIMARY KEY (id),
	CONSTRAINT excursion_plan_templates_steps_not_null NOT NULL steps,
	CONSTRAINT excursion_plan_templates_title_not_null NOT NULL title
);


-- public.organizations определение

-- Drop table

-- DROP TABLE public.organizations;

CREATE TABLE public.organizations (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	"name" varchar(200) NOT NULL,
	email varchar(254) NOT NULL,
	phone varchar(16) NOT NULL,
	password_hash varchar(100) NOT NULL,
	description text NULL,
	website varchar(255) NULL,
	is_active bool DEFAULT true NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	deleted_at timestamptz NULL,
	CONSTRAINT organizations_created_at_not_null NOT NULL created_at,
	CONSTRAINT organizations_email_format CHECK (((email)::text ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'::text)),
	CONSTRAINT organizations_email_not_null NOT NULL email,
	CONSTRAINT organizations_id_not_null NOT NULL id,
	CONSTRAINT organizations_is_active_not_null NOT NULL is_active,
	CONSTRAINT organizations_name_not_null NOT NULL name,
	CONSTRAINT organizations_password_hash_not_null NOT NULL password_hash,
	CONSTRAINT organizations_phone_format CHECK (((phone)::text ~ '^\+[1-9][0-9]{9,14}$'::text)),
	CONSTRAINT organizations_phone_not_null NOT NULL phone,
	CONSTRAINT organizations_pkey PRIMARY KEY (id),
	CONSTRAINT organizations_updated_at_not_null NOT NULL updated_at
);
CREATE UNIQUE INDEX organizations_email_uq ON public.organizations USING btree (lower((email)::text)) WHERE (deleted_at IS NULL);
CREATE UNIQUE INDEX organizations_phone_uq ON public.organizations USING btree (phone) WHERE (deleted_at IS NULL);

-- Table Triggers

create trigger trg_organizations_updated before
update
    on
    public.organizations for each row execute function public.set_updated_at();


-- public.themes определение

-- Drop table

-- DROP TABLE public.themes;

CREATE TABLE public.themes (
	id int2 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 32767 START 1 CACHE 1 NO CYCLE) NOT NULL,
	"name" varchar(80) NOT NULL,
	slug varchar(80) NOT NULL,
	CONSTRAINT themes_id_not_null NOT NULL id,
	CONSTRAINT themes_name_key UNIQUE (name),
	CONSTRAINT themes_name_not_null NOT NULL name,
	CONSTRAINT themes_pkey PRIMARY KEY (id),
	CONSTRAINT themes_slug_not_null NOT NULL slug
);
CREATE UNIQUE INDEX themes_slug_key ON public.themes USING btree (slug);


-- public.users определение

-- Drop table

-- DROP TABLE public.users;

CREATE TABLE public.users (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	full_name varchar(120) NOT NULL,
	email varchar(254) NOT NULL,
	phone varchar(16) NOT NULL,
	password_hash varchar(100) NOT NULL,
	is_active bool DEFAULT true NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	deleted_at timestamptz NULL,
	CONSTRAINT users_created_at_not_null NOT NULL created_at,
	CONSTRAINT users_email_format CHECK (((email)::text ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'::text)),
	CONSTRAINT users_email_not_null NOT NULL email,
	CONSTRAINT users_full_name_not_null NOT NULL full_name,
	CONSTRAINT users_id_not_null NOT NULL id,
	CONSTRAINT users_is_active_not_null NOT NULL is_active,
	CONSTRAINT users_password_hash_not_null NOT NULL password_hash,
	CONSTRAINT users_phone_format CHECK (((phone)::text ~ '^\+[1-9][0-9]{9,14}$'::text)),
	CONSTRAINT users_phone_not_null NOT NULL phone,
	CONSTRAINT users_pkey PRIMARY KEY (id),
	CONSTRAINT users_updated_at_not_null NOT NULL updated_at
);
CREATE UNIQUE INDEX users_email_uq ON public.users USING btree (lower((email)::text)) WHERE (deleted_at IS NULL);
CREATE UNIQUE INDEX users_phone_uq ON public.users USING btree (phone) WHERE (deleted_at IS NULL);

-- Table Triggers

create trigger trg_users_updated before
update
    on
    public.users for each row execute function public.set_updated_at();


-- public.guides определение

-- Drop table

-- DROP TABLE public.guides;

CREATE TABLE public.guides (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	organization_id int8 NOT NULL,
	full_name varchar(120) NOT NULL,
	bio text NULL,
	photo_url text NULL,
	languages _text DEFAULT '{rus}'::text[] NOT NULL,
	experience_years int2 NULL,
	rating_avg numeric(3, 2) DEFAULT 0 NOT NULL,
	reviews_count int4 DEFAULT 0 NOT NULL,
	is_published bool DEFAULT true NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	CONSTRAINT guides_created_at_not_null NOT NULL created_at,
	CONSTRAINT guides_experience_years_check CHECK ((experience_years >= 0)),
	CONSTRAINT guides_full_name_not_null NOT NULL full_name,
	CONSTRAINT guides_id_not_null NOT NULL id,
	CONSTRAINT guides_id_organization_id_key UNIQUE (id, organization_id),
	CONSTRAINT guides_is_published_not_null NOT NULL is_published,
	CONSTRAINT guides_languages_not_null NOT NULL languages,
	CONSTRAINT guides_organization_id_not_null NOT NULL organization_id,
	CONSTRAINT guides_pkey PRIMARY KEY (id),
	CONSTRAINT guides_rating_avg_not_null NOT NULL rating_avg,
	CONSTRAINT guides_reviews_count_not_null NOT NULL reviews_count,
	CONSTRAINT guides_updated_at_not_null NOT NULL updated_at,
	CONSTRAINT guides_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE CASCADE
);
CREATE INDEX guides_org_idx ON public.guides USING btree (organization_id);

-- Table Triggers

create trigger trg_guides_updated before
update
    on
    public.guides for each row execute function public.set_updated_at();


-- public.sessions определение

-- Drop table

-- DROP TABLE public.sessions;

CREATE TABLE public.sessions (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	user_id int8 NULL,
	organization_id int8 NULL,
	refresh_token_hash bpchar(64) NOT NULL,
	user_agent text NULL,
	ip_address inet NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	expires_at timestamptz DEFAULT now() + '30 days'::interval NOT NULL,
	revoked_at timestamptz NULL,
	CONSTRAINT sessions_created_at_not_null NOT NULL created_at,
	CONSTRAINT sessions_expires_at_not_null NOT NULL expires_at,
	CONSTRAINT sessions_id_not_null NOT NULL id,
	CONSTRAINT sessions_one_owner CHECK ((num_nonnulls(user_id, organization_id) = 1)),
	CONSTRAINT sessions_pkey PRIMARY KEY (id),
	CONSTRAINT sessions_refresh_token_hash_key UNIQUE (refresh_token_hash),
	CONSTRAINT sessions_refresh_token_hash_not_null NOT NULL refresh_token_hash,
	CONSTRAINT sessions_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE CASCADE,
	CONSTRAINT sessions_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);
CREATE INDEX auth_sessions_org_idx ON public.sessions USING btree (organization_id) WHERE (organization_id IS NOT NULL);
CREATE INDEX auth_sessions_user_idx ON public.sessions USING btree (user_id) WHERE (user_id IS NOT NULL);


-- public.support_requests определение

-- Drop table

-- DROP TABLE public.support_requests;

CREATE TABLE public.support_requests (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	user_id int8 NULL,
	organization_id int8 NULL,
	"name" varchar(120) NOT NULL,
	email varchar(254) NOT NULL,
	subject varchar(200) NULL,
	message text NOT NULL,
	status varchar(12) DEFAULT 'new'::character varying NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	CONSTRAINT support_requests_created_at_not_null NOT NULL created_at,
	CONSTRAINT support_requests_email_not_null NOT NULL email,
	CONSTRAINT support_requests_id_not_null NOT NULL id,
	CONSTRAINT support_requests_message_check CHECK (((char_length(message) >= 1) AND (char_length(message) <= 4000))),
	CONSTRAINT support_requests_message_not_null NOT NULL message,
	CONSTRAINT support_requests_name_not_null NOT NULL name,
	CONSTRAINT support_requests_one_owner CHECK ((num_nonnulls(user_id, organization_id) <= 1)),
	CONSTRAINT support_requests_pkey PRIMARY KEY (id),
	CONSTRAINT support_requests_status_check CHECK (((status)::text = ANY ((ARRAY['new'::character varying, 'in_progress'::character varying, 'closed'::character varying])::text[]))),
	CONSTRAINT support_requests_status_not_null NOT NULL status,
	CONSTRAINT support_requests_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE SET NULL,
	CONSTRAINT support_requests_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL
);


-- public.excursions определение

-- Drop table

-- DROP TABLE public.excursions;

CREATE TABLE public.excursions (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	organization_id int8 NOT NULL,
	guide_id int8 NOT NULL,
	plan_template_id int4 NULL,
	title varchar(200) NOT NULL,
	description text NULL,
	price numeric(10, 2) NOT NULL,
	duration_minutes int4 NOT NULL,
	max_participants int2 NOT NULL,
	meeting_point_address text NOT NULL,
	meeting_point_note text NULL,
	meeting_lat numeric(9, 6) NOT NULL,
	meeting_lng numeric(9, 6) NOT NULL,
	rating_avg numeric(3, 2) DEFAULT 0 NOT NULL,
	reviews_count int4 DEFAULT 0 NOT NULL,
	search_vector tsvector GENERATED ALWAYS AS (to_tsvector('russian'::regconfig, (COALESCE(title, ''::character varying)::text || ' '::text) || COALESCE(description, ''::text))) STORED NULL,
	"program" text NULL,
	status varchar(12) DEFAULT 'draft'::character varying NOT NULL,
	published_at timestamptz NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	CONSTRAINT excursions_created_at_not_null NOT NULL created_at,
	CONSTRAINT excursions_duration_minutes_check CHECK ((duration_minutes > 0)),
	CONSTRAINT excursions_duration_minutes_not_null NOT NULL duration_minutes,
	CONSTRAINT excursions_guide_id_not_null NOT NULL guide_id,
	CONSTRAINT excursions_id_not_null NOT NULL id,
	CONSTRAINT excursions_max_participants_check CHECK ((max_participants > 0)),
	CONSTRAINT excursions_max_participants_not_null NOT NULL max_participants,
	CONSTRAINT excursions_meeting_lat_check CHECK (((meeting_lat >= ('-90'::integer)::numeric) AND (meeting_lat <= (90)::numeric))),
	CONSTRAINT excursions_meeting_lat_not_null NOT NULL meeting_lat,
	CONSTRAINT excursions_meeting_lng_check CHECK (((meeting_lng >= ('-180'::integer)::numeric) AND (meeting_lng <= (180)::numeric))),
	CONSTRAINT excursions_meeting_lng_not_null NOT NULL meeting_lng,
	CONSTRAINT excursions_meeting_point_address_not_null NOT NULL meeting_point_address,
	CONSTRAINT excursions_organization_id_not_null NOT NULL organization_id,
	CONSTRAINT excursions_pkey PRIMARY KEY (id),
	CONSTRAINT excursions_price_check CHECK ((price >= (0)::numeric)),
	CONSTRAINT excursions_price_not_null NOT NULL price,
	CONSTRAINT excursions_rating_avg_not_null NOT NULL rating_avg,
	CONSTRAINT excursions_reviews_count_not_null NOT NULL reviews_count,
	CONSTRAINT excursions_status_check CHECK (((status)::text = ANY ((ARRAY['draft'::character varying, 'published'::character varying, 'unpublished'::character varying])::text[]))),
	CONSTRAINT excursions_status_not_null NOT NULL status,
	CONSTRAINT excursions_title_not_null NOT NULL title,
	CONSTRAINT excursions_updated_at_not_null NOT NULL updated_at,
	CONSTRAINT excursions_guide_id_organization_id_fkey FOREIGN KEY (guide_id,organization_id) REFERENCES public.guides(id,organization_id),
	CONSTRAINT excursions_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(id) ON DELETE CASCADE,
	CONSTRAINT excursions_plan_template_id_fkey FOREIGN KEY (plan_template_id) REFERENCES public.excursion_plan_templates(id) ON DELETE SET NULL
);
CREATE INDEX excursions_catalog_idx ON public.excursions USING btree (status, price, duration_minutes);
CREATE INDEX excursions_guide_idx ON public.excursions USING btree (guide_id, organization_id);
CREATE INDEX excursions_org_idx ON public.excursions USING btree (organization_id);
CREATE INDEX excursions_search_idx ON public.excursions USING gin (search_vector);

-- Table Triggers

create trigger trg_excursions_updated before
update
    on
    public.excursions for each row execute function public.set_updated_at();


-- public.favorites определение

-- Drop table

-- DROP TABLE public.favorites;

CREATE TABLE public.favorites (
	user_id int8 NOT NULL,
	excursion_id int8 NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	CONSTRAINT favorites_created_at_not_null NOT NULL created_at,
	CONSTRAINT favorites_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT favorites_pkey PRIMARY KEY (user_id, excursion_id),
	CONSTRAINT favorites_user_id_not_null NOT NULL user_id,
	CONSTRAINT favorites_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE,
	CONSTRAINT favorites_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE
);
CREATE INDEX favorites_excursion_idx ON public.favorites USING btree (excursion_id);


-- public.route_points определение

-- Drop table

-- DROP TABLE public.route_points;

CREATE TABLE public.route_points (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	excursion_id int8 NOT NULL,
	"position" int2 NOT NULL,
	title varchar(200) NOT NULL,
	description text NULL,
	lat numeric(9, 6) NOT NULL,
	lng numeric(9, 6) NOT NULL,
	CONSTRAINT route_points_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT route_points_excursion_id_position_key UNIQUE (excursion_id, "position"),
	CONSTRAINT route_points_id_not_null NOT NULL id,
	CONSTRAINT route_points_lat_check CHECK (((lat >= ('-90'::integer)::numeric) AND (lat <= (90)::numeric))),
	CONSTRAINT route_points_lat_not_null NOT NULL lat,
	CONSTRAINT route_points_lng_check CHECK (((lng >= ('-180'::integer)::numeric) AND (lng <= (180)::numeric))),
	CONSTRAINT route_points_lng_not_null NOT NULL lng,
	CONSTRAINT route_points_pkey PRIMARY KEY (id),
	CONSTRAINT route_points_position_check CHECK (("position" >= 0)),
	CONSTRAINT route_points_position_not_null NOT NULL "position",
	CONSTRAINT route_points_title_not_null NOT NULL title,
	CONSTRAINT route_points_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE
);
CREATE INDEX route_points_excursion_idx ON public.route_points USING btree (excursion_id);


-- public.excursion_photos определение

-- Drop table

-- DROP TABLE public.excursion_photos;

CREATE TABLE public.excursion_photos (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	excursion_id int8 NOT NULL,
	url text NOT NULL,
	"position" int2 DEFAULT 0 NOT NULL,
	is_cover bool DEFAULT false NOT NULL,
	CONSTRAINT excursion_photos_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT excursion_photos_id_not_null NOT NULL id,
	CONSTRAINT excursion_photos_is_cover_not_null NOT NULL is_cover,
	CONSTRAINT excursion_photos_pkey PRIMARY KEY (id),
	CONSTRAINT excursion_photos_position_not_null NOT NULL "position",
	CONSTRAINT excursion_photos_url_not_null NOT NULL url,
	CONSTRAINT excursion_photos_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX excursion_photos_one_cover ON public.excursion_photos USING btree (excursion_id) WHERE is_cover;


-- public.excursion_sessions определение

-- Drop table

-- DROP TABLE public.excursion_sessions;

CREATE TABLE public.excursion_sessions (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	excursion_id int8 NOT NULL,
	starts_at timestamptz NOT NULL,
	seats_total int2 NOT NULL,
	status varchar(10) DEFAULT 'open'::character varying NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	CONSTRAINT excursion_sessions_created_at_not_null NOT NULL created_at,
	CONSTRAINT excursion_sessions_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT excursion_sessions_excursion_id_starts_at_key UNIQUE (excursion_id, starts_at),
	CONSTRAINT excursion_sessions_id_not_null NOT NULL id,
	CONSTRAINT excursion_sessions_pkey PRIMARY KEY (id),
	CONSTRAINT excursion_sessions_seats_total_check CHECK ((seats_total > 0)),
	CONSTRAINT excursion_sessions_seats_total_not_null NOT NULL seats_total,
	CONSTRAINT excursion_sessions_starts_at_not_null NOT NULL starts_at,
	CONSTRAINT excursion_sessions_status_check CHECK (((status)::text = ANY ((ARRAY['open'::character varying, 'closed'::character varying, 'cancelled'::character varying])::text[]))),
	CONSTRAINT excursion_sessions_status_not_null NOT NULL status,
	CONSTRAINT excursion_sessions_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE
);
CREATE INDEX excursion_sessions_start_idx ON public.excursion_sessions USING btree (starts_at) WHERE ((status)::text = 'open'::text);

CREATE FUNCTION public.check_session_capacity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    occupied bigint;
BEGIN
    IF NEW.seats_total >= OLD.seats_total THEN
        RETURN NEW;
    END IF;

    SELECT COALESCE(sum(seats), 0)
    INTO occupied
    FROM public.bookings
    WHERE session_id = OLD.id AND status IN ('pending', 'confirmed');

    IF NEW.seats_total < occupied THEN
        RAISE EXCEPTION 'Вместимость сеанса % меньше числа забронированных мест (%)',
            OLD.id, occupied USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

-- Table Triggers

create trigger trg_excursion_sessions_capacity before
update
    of seats_total on
    public.excursion_sessions for each row execute function public.check_session_capacity();


-- public.excursion_themes определение

-- Drop table

-- DROP TABLE public.excursion_themes;

CREATE TABLE public.excursion_themes (
	excursion_id int8 NOT NULL,
	theme_id int2 NOT NULL,
	CONSTRAINT excursion_themes_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT excursion_themes_pkey PRIMARY KEY (excursion_id, theme_id),
	CONSTRAINT excursion_themes_theme_id_not_null NOT NULL theme_id,
	CONSTRAINT excursion_themes_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE,
	CONSTRAINT excursion_themes_theme_id_fkey FOREIGN KEY (theme_id) REFERENCES public.themes(id) ON DELETE CASCADE
);
CREATE INDEX excursion_themes_theme_idx ON public.excursion_themes USING btree (theme_id);


-- public.bookings определение

-- Drop table

-- DROP TABLE public.bookings;

CREATE TABLE public.bookings (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	user_id int8 NOT NULL,
	session_id int8 NOT NULL,
	seats int2 NOT NULL,
	total_price numeric(10, 2) NOT NULL,
	status varchar(10) DEFAULT 'pending'::character varying NOT NULL,
	payment_status varchar(10) DEFAULT 'unpaid'::character varying NOT NULL,
	"comment" text NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	cancelled_at timestamptz NULL,
	CONSTRAINT bookings_created_at_not_null NOT NULL created_at,
	CONSTRAINT bookings_id_not_null NOT NULL id,
	CONSTRAINT bookings_payment_status_check CHECK (((payment_status)::text = ANY ((ARRAY['unpaid'::character varying, 'paid'::character varying, 'refunded'::character varying])::text[]))),
	CONSTRAINT bookings_payment_status_not_null NOT NULL payment_status,
	CONSTRAINT bookings_pkey PRIMARY KEY (id),
	CONSTRAINT bookings_seats_check CHECK ((seats > 0)),
	CONSTRAINT bookings_seats_not_null NOT NULL seats,
	CONSTRAINT bookings_session_id_not_null NOT NULL session_id,
	CONSTRAINT bookings_status_check CHECK (((status)::text = ANY ((ARRAY['pending'::character varying, 'confirmed'::character varying, 'cancelled'::character varying, 'completed'::character varying])::text[]))),
	CONSTRAINT bookings_status_not_null NOT NULL status,
	CONSTRAINT bookings_total_price_check CHECK ((total_price >= (0)::numeric)),
	CONSTRAINT bookings_total_price_not_null NOT NULL total_price,
	CONSTRAINT bookings_updated_at_not_null NOT NULL updated_at,
	CONSTRAINT bookings_user_id_not_null NOT NULL user_id,
	CONSTRAINT bookings_session_id_fkey FOREIGN KEY (session_id) REFERENCES public.excursion_sessions(id) ON DELETE RESTRICT,
	CONSTRAINT bookings_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT
);
CREATE INDEX bookings_session_idx ON public.bookings USING btree (session_id);
CREATE INDEX bookings_user_idx ON public.bookings USING btree (user_id, created_at DESC);

CREATE FUNCTION public.check_booking_capacity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    capacity integer;
    occupied bigint;
    previous_booking_id bigint;
BEGIN
    IF NEW.status NOT IN ('pending', 'confirmed') THEN
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF NEW.session_id = OLD.session_id
           AND OLD.status IN ('pending', 'confirmed')
           AND NEW.seats <= OLD.seats THEN
            RETURN NEW;
        END IF;
        previous_booking_id := OLD.id;
    END IF;

    SELECT seats_total
    INTO capacity
    FROM public.excursion_sessions
    WHERE id = NEW.session_id
    FOR NO KEY UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Сеанс % не найден', NEW.session_id USING ERRCODE = '23503';
    END IF;

    SELECT COALESCE(sum(seats), 0)
    INTO occupied
    FROM public.bookings
    WHERE session_id = NEW.session_id
      AND status IN ('pending', 'confirmed')
      AND id IS DISTINCT FROM previous_booking_id;

    IF occupied + NEW.seats > capacity THEN
        RAISE EXCEPTION 'Недостаточно мест в сеансе %. Доступно: %',
            NEW.session_id, greatest(0, capacity - occupied) USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;

-- Table Triggers

create trigger trg_bookings_updated before
update
    on
    public.bookings for each row execute function public.set_updated_at();
create trigger trg_bookings_capacity before
insert
    or
update
    of seats,
    status,
    session_id on
    public.bookings for each row execute function public.check_booking_capacity();


-- public.reviews определение

-- Drop table

-- DROP TABLE public.reviews;

CREATE TABLE public.reviews (
	id int8 GENERATED ALWAYS AS IDENTITY( INCREMENT BY 1 MINVALUE 1 MAXVALUE 9223372036854775807 START 1 CACHE 1 NO CYCLE) NOT NULL,
	booking_id int8 NOT NULL,
	user_id int8 NOT NULL,
	excursion_id int8 NOT NULL,
	guide_id int8 NOT NULL,
	rating int2 NOT NULL,
	"comment" text NOT NULL,
	created_at timestamptz DEFAULT now() NOT NULL,
	updated_at timestamptz DEFAULT now() NOT NULL,
	is_hidden boolean DEFAULT false NOT NULL,
	CONSTRAINT reviews_booking_id_key UNIQUE (booking_id),
	CONSTRAINT reviews_booking_id_not_null NOT NULL booking_id,
	CONSTRAINT reviews_comment_check CHECK (((char_length(comment) >= 1) AND (char_length(comment) <= 2000))),
	CONSTRAINT reviews_comment_not_null NOT NULL comment,
	CONSTRAINT reviews_created_at_not_null NOT NULL created_at,
	CONSTRAINT reviews_excursion_id_not_null NOT NULL excursion_id,
	CONSTRAINT reviews_guide_id_not_null NOT NULL guide_id,
	CONSTRAINT reviews_id_not_null NOT NULL id,
	CONSTRAINT reviews_pkey PRIMARY KEY (id),
	CONSTRAINT reviews_rating_check CHECK (((rating >= 1) AND (rating <= 5))),
	CONSTRAINT reviews_rating_not_null NOT NULL rating,
	CONSTRAINT reviews_updated_at_not_null NOT NULL updated_at,
	CONSTRAINT reviews_user_id_not_null NOT NULL user_id,
	CONSTRAINT reviews_booking_id_fkey FOREIGN KEY (booking_id) REFERENCES public.bookings(id) ON DELETE RESTRICT,
	CONSTRAINT reviews_excursion_id_fkey FOREIGN KEY (excursion_id) REFERENCES public.excursions(id) ON DELETE CASCADE,
	CONSTRAINT reviews_guide_id_fkey FOREIGN KEY (guide_id) REFERENCES public.guides(id) ON DELETE CASCADE,
	CONSTRAINT reviews_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT
);
CREATE INDEX reviews_excursion_idx ON public.reviews USING btree (excursion_id, created_at DESC);
CREATE INDEX reviews_guide_idx ON public.reviews USING btree (guide_id);

CREATE FUNCTION public.reviews_aggregates_trg()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    excursion_ids bigint[] := ARRAY[]::bigint[];
    guide_ids bigint[] := ARRAY[]::bigint[];
    target_id bigint;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        excursion_ids := array_append(excursion_ids, OLD.excursion_id);
        guide_ids := array_append(guide_ids, OLD.guide_id);
    END IF;

    IF TG_OP <> 'DELETE' THEN
        excursion_ids := array_append(excursion_ids, NEW.excursion_id);
        guide_ids := array_append(guide_ids, NEW.guide_id);
    END IF;

    FOR target_id IN
        SELECT id FROM public.excursions
        WHERE id = ANY(excursion_ids)
        ORDER BY id FOR NO KEY UPDATE
    LOOP
        UPDATE public.excursions
        SET (rating_avg, reviews_count) = (
            SELECT COALESCE(round(avg(rating), 2), 0), count(*)
            FROM public.reviews
            WHERE excursion_id = target_id AND NOT is_hidden
        )
        WHERE id = target_id;
    END LOOP;

    FOR target_id IN
        SELECT id FROM public.guides
        WHERE id = ANY(guide_ids)
        ORDER BY id FOR NO KEY UPDATE
    LOOP
        UPDATE public.guides
        SET (rating_avg, reviews_count) = (
            SELECT COALESCE(round(avg(rating), 2), 0), count(*)
            FROM public.reviews
            WHERE guide_id = target_id AND NOT is_hidden
        )
        WHERE id = target_id;
    END LOOP;

    RETURN NULL;
END;
$$;

-- Table Triggers

create trigger trg_reviews_updated before
update
    on
    public.reviews for each row execute function public.set_updated_at();
create trigger trg_reviews_aggregates after
insert
    or
delete
    or
update
    of rating,
    excursion_id,
    guide_id,
    is_hidden on
    public.reviews for each row execute function public.reviews_aggregates_trg();
