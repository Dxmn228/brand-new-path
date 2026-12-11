import { addTicket } from './cart.js';
import { assetUrl, excursionLink, formatPrice, getCatalogData, getExcursion, getExcursions } from './catalog-data.js';

const catalog = document.querySelector('#database-catalog');
const status = document.querySelector('#catalog-status');
const more = document.querySelector('#catalog-more');
const home = catalog.dataset.mode === 'home';
const id = home ? null : new URLSearchParams(location.search).get('id');
const dateFormat = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });
let page = 1;

function node(tag, value = '', className = '') {
    const element = document.createElement(tag);
    if (value) element.textContent = value;
    if (className) element.className = className;
    return element;
}

function image(source, alt = '') {
    const src = assetUrl(source);
    if (!src) return null;
    const photo = node('img');
    photo.src = src;
    photo.alt = alt;
    photo.width = 480;
    photo.height = 320;
    photo.loading = 'lazy';
    photo.addEventListener('error', () => photo.remove(), { once: true });
    return photo;
}

function addStops(card, tour) {
    const stops = node('ol', '', 'catalog-stops');
    const photos = tour.photos ?? [];
    const points = tour.route_points ?? [];
    const places = new Map((tour.places ?? []).map(place => [place.slug, place]));
    const routeSlugs = new Set(points.map(point => point.place_slug));
    const stopsToRender = points.map((point, index) => {
        const place = places.get(point.place_slug);
        return {
            slug: point.place_slug,
            title: place?.title ?? point.title,
            source: place?.photo_url ?? point.photo_url ?? photos[index]?.url,
        };
    });
    for (const place of places.values()) {
        if (!routeSlugs.has(place.slug)) {
            stopsToRender.push({ slug: place.slug, title: place.title, source: place.photo_url });
        }
    }

    if (stopsToRender.length) {
        for (const { slug, title, source } of stopsToRender) {
            const item = node('li');
            const stop = node(slug ? 'a' : 'div', '', 'catalog-stop');
            if (slug) stop.href = 'place.html?' + new URLSearchParams({ slug });
            const photo = image(source);
            if (photo) stop.append(photo);
            stop.append(node('span', title));
            item.append(stop);
            stops.append(item);
        }
    } else {
        const sources = id && photos.length ? photos.map(photo => photo.url) : [tour.cover_url];
        for (const source of sources) {
            const photo = image(source, tour.title);
            if (!photo) continue;
            const item = node('li', '', 'catalog-stop');
            item.append(photo);
            stops.append(item);
        }
    }
    if (stops.childElementCount) card.append(stops);
}

function addRoute(card, tour) {
    if (!tour.route_points || tour.route_points.length < 2) return;
    const coordinates = tour.route_points.map(point => point.latitude + ',' + point.longitude);
    const osm = new URL('https://www.openstreetmap.org/directions');
    osm.searchParams.set('engine', tour.travel_mode === 'car' ? 'fossgis_osrm_car' : 'fossgis_osrm_foot');
    osm.searchParams.set('route', coordinates.join(';'));
    const wrapper = node('p', '', 'catalog-route');
    const route = node('a', 'Маршрут на OpenStreetMap ↗');
    route.href = osm.href;
    route.target = '_blank';
    route.rel = 'noopener';
    wrapper.append(route);
    card.append(wrapper);
}

function renderTour(tour) {
    const card = node('article', '', 'catalog-tour');
    card.id = tour.slug || 'tour-' + tour.id;
    const heading = node('h2');
    if (id) {
        heading.textContent = tour.title;
    } else {
        const link = node('a', tour.title);
        link.href = excursionLink(tour.id);
        heading.append(link);
    }
    card.append(heading);
    addStops(card, tour);

    const summary = node('p', '', 'catalog-meta');
    summary.textContent = [
        formatPrice(Number(tour.price)), tour.duration_minutes + ' мин',
        tour.guide?.full_name, tour.organization?.name,
    ].filter(Boolean).join(' · ');
    card.append(summary);
    if (id && tour.meeting_point_address) {
        card.append(node('p', 'Место встречи — ' + tour.meeting_point_address, 'catalog-meta'));
    }

    if (!home && (tour.description || tour.program)) {
        const copy = node('div', '', 'catalog-description');
        for (const text of [tour.description, tour.program]) {
            for (const paragraph of text?.split(/\n\s*\n/) ?? []) copy.append(node('p', paragraph));
        }
        card.append(copy);
    }
    if (!home) addRoute(card, tour);
    const button = node('button', home ? 'Купить в один клик' : 'Добавить в корзину', 'quick-buy');
    button.type = 'button';
    button.addEventListener('click', () => {
        if (home) document.dispatchEvent(new CustomEvent('quick-order', { detail: tour }));
        else addTicket(tour);
    });
    card.append(button);
    return card;
}

async function loadDetails(card, tour) {
    const sessions = node('section', '', 'catalog-detail');
    const reviews = node('section', '', 'catalog-detail');
    sessions.append(node('h3', 'Ближайшие сеансы'));
    reviews.append(node('h3', 'Отзывы'));
    if (tour.reviews_count) {
        reviews.append(node('p', 'Средняя оценка: ' + Number(tour.rating_avg) + ' / 5 · Отзывов: ' + tour.reviews_count));
    }
    card.append(sessions, reviews);
    const [available, opinions] = await Promise.allSettled([
        getCatalogData('/excursions/' + tour.id + '/sessions'),
        getCatalogData('/excursions/' + tour.id + '/reviews'),
    ]);
    if (available.status !== 'fulfilled' || !available.value.length) {
        sessions.append(node('p', available.status === 'fulfilled' ? 'Опубликованных дат пока нет.' : 'Сеансы не загрузились.'));
    } else {
        const list = node('ul');
        for (const slot of available.value) {
            list.append(node('li', dateFormat.format(new Date(slot.starts_at)) + ' · Свободно мест: ' + slot.seats_left));
        }
        sessions.append(list);
    }
    if (opinions.status !== 'fulfilled' || !opinions.value.items.length) {
        reviews.append(node('p', opinions.status === 'fulfilled' ? 'Отзывов пока нет.' : 'Отзывы не загрузились.'));
    } else {
        const list = node('ul');
        for (const review of opinions.value.items) {
            list.append(node('li', review.rating + ' / 5' + (review.comment ? ' · ' + review.comment : '')));
        }
        reviews.append(list);
    }
}

async function loadCatalog() {
    status.textContent = 'Загружаем экскурсии…';
    if (more) more.disabled = true;
    try {
        if (id) {
            if (!/^[1-9]\d*$/.test(id)) throw new Error('Экскурсия не найдена.');
            const tour = await getExcursion(id);
            const card = renderTour(tour);
            catalog.replaceChildren(card);
            status.textContent = '';
            await loadDetails(card, tour);
            return;
        }

        const params = new URLSearchParams({ page, page_size: home ? 3 : 6 });
        const data = await getExcursions(params);
        const tours = await Promise.all(data.items.map(tour => getExcursion(tour.id).catch(() => tour)));
        catalog.append(...tours.map(renderTour));
        status.textContent = !catalog.childElementCount ? 'Опубликованных экскурсий пока нет.' : '';
        if (more) more.hidden = page >= data.pages;
        if (page === 1 && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
        page += 1;
    } catch (error) {
        status.textContent = error.message;
    } finally {
        if (more) more.disabled = false;
    }
}

more?.addEventListener('click', loadCatalog);
loadCatalog();
