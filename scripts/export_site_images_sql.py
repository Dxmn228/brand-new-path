"""Export an SQL import containing the site's existing image bytes."""


import argparse
from pathlib import Path
from urllib.parse import quote



FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
SITE_IMAGES = (
    ("Экскурсии по духовным местам", ("pokrovski_church.jpg", "novodevichi_church.jpg"),
     "Мишаня", "guide-2.svg"),
    ("В мире животных", ("monkey_planet.jpg", "farm_vdnh.jpg"),
     "Арсений Евгеньевич", "guide-3.svg"),
    ("Культурное просвещение", ("patriarshi.jpg", "evreiski_museum.jpg"),
     "Масяня", "guide-1.svg"),
)



def literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"



def image_bytes(relative_path: str) -> str:
    data = (FRONTEND / relative_path).read_bytes()
    if not data:
        raise ValueError(f"Image is empty: {relative_path}")
    return f"decode('{data.hex()}', 'hex')"



def excursion_photo_sql(filename: str, position: int) -> str:
    relative_path = "visual elements for main page/" + filename
    old_url = literal(quote(relative_path))
    plain_url = literal(relative_path)
    is_cover = "false"
    if position == 0:
        is_cover = (
            "NOT EXISTS (SELECT 1 FROM public.excursion_photos "
            "WHERE excursion_id = tour.id AND is_cover)"
        )
    return f"""
    SELECT p.id INTO photo_id
    FROM public.excursion_photos AS p
    WHERE p.excursion_id = tour.id
     AND (
        p.url IN ({old_url}, {plain_url})
        OR (p.position = {position} AND p.url = '/site-media/excursion-photos/' || p.id)
     )
    ORDER BY p.id LIMIT 1;


    IF photo_id IS NULL THEN
        INSERT INTO public.excursion_photos (excursion_id, url, position, is_cover)
        VALUES (tour.id, {old_url}, {position}, {is_cover})
        RETURNING id INTO photo_id;
    END IF;


    UPDATE public.excursion_photos
    SET image_data = {image_bytes(relative_path)},
        image_content_type = 'image/jpeg',
        url = '/site-media/excursion-photos/' || id
    WHERE id = photo_id;
"""



def tour_sql(title: str, photos: tuple[str, str], guide: str, portrait: str) -> str:
    return f"""
    SELECT id, organization_id INTO STRICT tour
    FROM public.excursions
    WHERE title = {literal(title)} AND status = 'published';
{''.join(excursion_photo_sql(filename, index) for index, filename in enumerate(photos))}
    INSERT INTO public.guides (organization_id, full_name, is_published)
    SELECT tour.organization_id, {literal(guide)}, true
    WHERE NOT EXISTS (
        SELECT 1 FROM public.guides
        WHERE organization_id = tour.organization_id AND full_name = {literal(guide)}
    );


    SELECT id INTO STRICT guide_id
    FROM public.guides
    WHERE organization_id = tour.organization_id AND full_name = {literal(guide)};


    UPDATE public.guides
    SET image_data = {image_bytes('guide-portraits/' + portrait)},
        image_content_type = 'image/svg+xml',
        photo_url = '/site-media/guides/' || id
    WHERE id = guide_id;
"""



def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to a new SQL file")
    args = parser.parse_args()
    statements = "".join(tour_sql(*tour) for tour in SITE_IMAGES)
    sql = f"""-- Run as the table owner on the database used by the backend.
BEGIN;


ALTER TABLE public.excursion_photos
    ADD COLUMN IF NOT EXISTS image_data bytea,
    ADD COLUMN IF NOT EXISTS image_content_type varchar(32);


ALTER TABLE public.guides
    ADD COLUMN IF NOT EXISTS image_data bytea,
    ADD COLUMN IF NOT EXISTS image_content_type varchar(32);


DO $$
DECLARE
    tour record;
    photo_id bigint;
    guide_id bigint;
BEGIN
{statements}
END;
$$;


COMMIT;
"""
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        output.write(sql)
    print(args.output.resolve())



if __name__ == "__main__":
    main()