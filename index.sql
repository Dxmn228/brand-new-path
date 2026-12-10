CREATE INDEX excursions_catalog_idx ON public.excursions USING btree (status, price, duration_minutes);

CREATE INDEX excursions_guide_idx ON public.excursions USING btree (guide_id, organization_id);

CREATE INDEX excursions_org_idx ON public.excursions USING btree (organization_id);

CREATE UNIQUE INDEX excursions_pkey ON public.excursions USING btree (id);

CREATE INDEX excursions_search_idx ON public.excursions USING gin (search_vector);

CREATE UNIQUE INDEX excursion_plan_templates_pkey ON public.excursion_plan_templates USING btree (id);

CREATE UNIQUE INDEX organizations_email_uq ON public.organizations USING btree (lower((email)::text)) WHERE (deleted_at IS NULL);

CREATE UNIQUE INDEX organizations_phone_uq ON public.organizations USING btree (phone) WHERE (deleted_at IS NULL);

CREATE UNIQUE INDEX organizations_pkey ON public.organizations USING btree (id);

CREATE UNIQUE INDEX themes_name_key ON public.themes USING btree (name);

CREATE UNIQUE INDEX themes_pkey ON public.themes USING btree (id);

CREATE UNIQUE INDEX themes_slug_key ON public.themes USING btree (slug);

CREATE UNIQUE INDEX users_email_uq ON public.users USING btree (lower((email)::text)) WHERE (deleted_at IS NULL);

CREATE UNIQUE INDEX users_phone_uq ON public.users USING btree (phone) WHERE (deleted_at IS NULL);

CREATE UNIQUE INDEX users_pkey ON public.users USING btree (id);

CREATE UNIQUE INDEX guides_id_organization_id_key ON public.guides USING btree (id, organization_id);

CREATE INDEX guides_org_idx ON public.guides USING btree (organization_id);

CREATE UNIQUE INDEX guides_pkey ON public.guides USING btree (id);

CREATE INDEX auth_sessions_org_idx ON public.sessions USING btree (organization_id) WHERE (organization_id IS NOT NULL);

CREATE INDEX auth_sessions_user_idx ON public.sessions USING btree (user_id) WHERE (user_id IS NOT NULL);

CREATE UNIQUE INDEX sessions_pkey ON public.sessions USING btree (id);

CREATE UNIQUE INDEX sessions_refresh_token_hash_key ON public.sessions USING btree (refresh_token_hash);

CREATE UNIQUE INDEX support_requests_pkey ON public.support_requests USING btree (id);

CREATE INDEX favorites_excursion_idx ON public.favorites USING btree (excursion_id);

CREATE UNIQUE INDEX favorites_pkey ON public.favorites USING btree (user_id, excursion_id);

CREATE UNIQUE INDEX route_points_excursion_id_position_key ON public.route_points USING btree (excursion_id, "position");

CREATE INDEX route_points_excursion_idx ON public.route_points USING btree (excursion_id);

CREATE UNIQUE INDEX route_points_pkey ON public.route_points USING btree (id);

CREATE UNIQUE INDEX excursion_photos_one_cover ON public.excursion_photos USING btree (excursion_id) WHERE is_cover;

CREATE UNIQUE INDEX excursion_photos_pkey ON public.excursion_photos USING btree (id);

CREATE UNIQUE INDEX excursion_sessions_excursion_id_starts_at_key ON public.excursion_sessions USING btree (excursion_id, starts_at);

CREATE UNIQUE INDEX excursion_sessions_pkey ON public.excursion_sessions USING btree (id);

CREATE INDEX excursion_sessions_start_idx ON public.excursion_sessions USING btree (starts_at) WHERE ((status)::text = 'open'::text);

CREATE UNIQUE INDEX excursion_themes_pkey ON public.excursion_themes USING btree (excursion_id, theme_id);

CREATE INDEX excursion_themes_theme_idx ON public.excursion_themes USING btree (theme_id);

CREATE UNIQUE INDEX bookings_pkey ON public.bookings USING btree (id);

CREATE INDEX bookings_session_idx ON public.bookings USING btree (session_id);

CREATE INDEX bookings_user_idx ON public.bookings USING btree (user_id, created_at DESC);

CREATE UNIQUE INDEX reviews_booking_id_key ON public.reviews USING btree (booking_id);

CREATE INDEX reviews_excursion_idx ON public.reviews USING btree (excursion_id, created_at DESC);

CREATE INDEX reviews_guide_idx ON public.reviews USING btree (guide_id);

CREATE UNIQUE INDEX reviews_pkey ON public.reviews USING btree (id);