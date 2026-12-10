-- DROP FUNCTION public.check_booking_capacity();

CREATE OR REPLACE FUNCTION public.check_booking_capacity()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
  v_total  int;
  v_status text;
  v_starts timestamptz;
  v_taken  int;
BEGIN
  -- места занимают только pending/confirmed
  IF NEW.status NOT IN ('pending','confirmed') THEN
    RETURN NEW;
  END IF;

  -- UPDATE без роста нагрузки (напр. pending -> confirmed) не перепроверяем
  IF TG_OP = 'UPDATE'
     AND OLD.status IN ('pending','confirmed')
     AND OLD.session_id = NEW.session_id
     AND NEW.seats <= OLD.seats THEN
    RETURN NEW;
  END IF;

  -- блокировка сеанса: параллельные брони одного сеанса выполняются по очереди
  SELECT seats_total, status, starts_at
    INTO v_total, v_status, v_starts
    FROM public.excursion_sessions
   WHERE id = NEW.session_id
     FOR UPDATE;

  IF NOT FOUND OR v_status <> 'open' OR v_starts <= now() THEN
    RAISE EXCEPTION 'Запись на этот сеанс недоступна' USING ERRCODE = 'BK002';
  END IF;

  SELECT COALESCE(SUM(seats), 0)
    INTO v_taken
    FROM public.bookings
   WHERE session_id = NEW.session_id
     AND status IN ('pending','confirmed')
     AND id <> NEW.id;

  IF v_taken + NEW.seats > v_total THEN
    RAISE EXCEPTION 'Недостаточно мест: свободно %, запрошено %',
      GREATEST(v_total - v_taken, 0), NEW.seats
      USING ERRCODE = 'BK001';
  END IF;

  RETURN NEW;
END;
$function$
;

-- DROP FUNCTION public.check_session_capacity();

CREATE OR REPLACE FUNCTION public.check_session_capacity()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
DECLARE
  v_taken int;
BEGIN
  IF NEW.seats_total < OLD.seats_total THEN
    SELECT COALESCE(SUM(seats), 0) INTO v_taken
      FROM public.bookings
     WHERE session_id = NEW.id AND status IN ('pending','confirmed');
    IF v_taken > NEW.seats_total THEN
      RAISE EXCEPTION 'На сеанс уже занято % мест', v_taken USING ERRCODE = 'BK001';
    END IF;
  END IF;
  RETURN NEW;
END;
$function$
;

-- DROP FUNCTION public.recalc_excursion_rating(int8);

CREATE OR REPLACE FUNCTION public.recalc_excursion_rating(p_id bigint)
 RETURNS void
 LANGUAGE sql
AS $function$
  UPDATE public.excursions e
     SET rating_avg    = COALESCE(r.avg_rating, 0),
         reviews_count = COALESCE(r.cnt, 0)
    FROM (SELECT AVG(rating)::numeric(3,2) AS avg_rating, COUNT(*)::int AS cnt
            FROM public.reviews WHERE excursion_id = p_id) r
   WHERE e.id = p_id;
$function$
;

-- DROP FUNCTION public.recalc_guide_rating(int8);

CREATE OR REPLACE FUNCTION public.recalc_guide_rating(p_id bigint)
 RETURNS void
 LANGUAGE sql
AS $function$
  UPDATE public.guides g
     SET rating_avg    = COALESCE(r.avg_rating, 0),
         reviews_count = COALESCE(r.cnt, 0)
    FROM (SELECT AVG(rating)::numeric(3,2) AS avg_rating, COUNT(*)::int AS cnt
            FROM public.reviews WHERE guide_id = p_id) r
   WHERE g.id = p_id;
$function$
;

-- DROP FUNCTION public.reviews_aggregates_trg();

CREATE OR REPLACE FUNCTION public.reviews_aggregates_trg()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
  IF TG_OP IN ('INSERT', 'UPDATE') THEN
    PERFORM public.recalc_excursion_rating(NEW.excursion_id);
    PERFORM public.recalc_guide_rating(NEW.guide_id);
  END IF;
  -- удаление отзыва или перенос на другую экскурсию/гида: пересчитать «старых»
  IF TG_OP = 'DELETE'
     OR (TG_OP = 'UPDATE' AND OLD.excursion_id <> NEW.excursion_id) THEN
    PERFORM public.recalc_excursion_rating(OLD.excursion_id);
  END IF;
  IF TG_OP = 'DELETE'
     OR (TG_OP = 'UPDATE' AND OLD.guide_id <> NEW.guide_id) THEN
    PERFORM public.recalc_guide_rating(OLD.guide_id);
  END IF;
  RETURN NULL;
END;
$function$
;

-- DROP FUNCTION public.set_updated_at();

CREATE OR REPLACE FUNCTION public.set_updated_at()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$function$
;