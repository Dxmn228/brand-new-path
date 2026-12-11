import { addTicket, refreshCartAccount } from './cart.js';
import { OrderSignInRequiredError } from './demo-order.js';
import { assetUrl, excursionLink, formatPrice, getCatalogData, getExcursion, getExcursions } from './catalog-data.js';
import { configureCatalogFilters } from './catalog-filters.js';
import { createFavoriteButton } from './favorites.js';

const catalog = document.querySelector('#database-catalog');
const status = document.querySelector('#catalog-status');
const more = document.querySelector('#catalog-more');
const home = catalog.dataset.mode === 'home';
const query = new URLSearchParams(location.search);
const id = home ? null : query.get('id');
const filterSection = document.querySelector('#catalog-filters');
const filters = filterSection && !id ? configureCatalogFilters(filterSection, query) : new URLSearchParams();
const dateFormat = new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow',
});
const catalogDay = new Intl.DateTimeFormat('sv-SE', {
    year: 'numeric', month: '2-digit', day: '2-digit', timeZone: 'Europe/Moscow',
});
const detailLoaders = new WeakMap();
const detailObserver = !id && !home && typeof IntersectionObserver !== 'undefined'
    ? new IntersectionObserver((entries, observer) => {
        for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            observer.unobserve(entry.target);
            detailLoaders.get(entry.target)();
            detailLoaders.delete(entry.target);
        }
    }, { rootMargin: '300px' })
    : null;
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
    if (home) {
        card.append(heading);
    } else {
        const titleRow = node('div', '', 'catalog-tour-heading');
        const favoriteFeedback = node('p', '', 'favorite-feedback');
        favoriteFeedback.setAttribute('role', 'status');
        titleRow.append(heading, createFavoriteButton(tour, favoriteFeedback));
        card.append(titleRow, favoriteFeedback);
    }
    addStops(card, tour);

    const summary = node('p', '', 'catalog-meta');
    summary.textContent = [
        formatPrice(Number(tour.price)), tour.duration_minutes + ' мин',
        tour.guide?.full_name, tour.organization?.name,
        !home && !id && (tour.reviews_count
            ? Number(tour.rating_avg).toLocaleString('ru-RU') + ' из 5'
            : 'Пока без оценки'),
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
    card.append(button);
    if (home) {
        button.addEventListener('click', () => document.dispatchEvent(new CustomEvent('quick-order', { detail: tour })));
    } else {
        const orderStatus = node('p', '', 'catalog-order-status');
        orderStatus.setAttribute('role', 'status');
        const signIn = node('button', 'Войти в аккаунт', 'catalog-sign-in');
        signIn.type = 'button';
        signIn.hidden = true;
        signIn.addEventListener('click', () => {
            open_user_window();
            document.querySelector('#login-form [name="identifier"]')?.focus();
        });
        card.append(orderStatus, signIn);
        button.addEventListener('click', async () => {
            if (button.disabled) return;
            button.disabled = true;
            signIn.hidden = true;
            orderStatus.textContent = 'Проверяем возможность заказа…';
            try {
                const account = await refreshCartAccount();
                await addTicket(tour, account);
                orderStatus.textContent = '';
            } catch (error) {
                orderStatus.textContent = error.message;
                signIn.hidden = !(error instanceof OrderSignInRequiredError);
            } finally {
                button.disabled = false;
            }
        });
    }
    if (!home) addDetails(card, tour);
    return card;
}

function addDetails(card, tour) {
    const details = node('div', '', 'catalog-details');
    const sessions = node('section', '', 'catalog-detail');
    const reviews = node('section', '', 'catalog-detail');
    sessions.id = 'excursion-sessions-' + tour.id;
    reviews.id = 'excursion-reviews-' + tour.id;
    sessions.append(node('h3', 'Ближайшие сеансы'));
    reviews.append(node('h3', 'Отзывы'));
    if (tour.reviews_count) {
        reviews.append(node('p', 'Средняя оценка: ' + Number(tour.rating_avg) + ' / 5 · Отзывов: ' + tour.reviews_count));
    }
    const sessionContent = node('div');
    const reviewContent = node('div');
    sessions.append(sessionContent);
    reviews.append(reviewContent);
    details.append(sessions, reviews);
    card.append(details);
    const load = () => {
        loadSessions(sessionContent, tour.id);
        loadReviews(reviewContent, tour.id);
    };
    if (detailObserver) {
        detailLoaders.set(details, load);
        detailObserver.observe(details);
    } else {
        load();
    }
}

function showDetailList(container, items, describe, emptyMessage) {
    if (items.length) {
        const list = node('ul');
        for (const item of items) list.append(node('li', describe(item)));
        container.replaceChildren(list);
    } else {
        container.replaceChildren(node('p', emptyMessage));
    }
}

function addDetailLink(container, tourId, anchor, label) {
    const link = node('a', label);
    link.href = excursionLink(tourId) + '#' + anchor;
    container.append(link);
}

async function loadSessions(container, tourId) {
    container.textContent = 'Загружаем сеансы…';
    const from = filters.get('date_from');
    const to = filters.get('date_to');
    try {
        let sessions = await getCatalogData('/excursions/' + tourId + '/sessions');
        if (from || to) {
            sessions = sessions.filter(slot => {
                const day = catalogDay.format(new Date(slot.starts_at));
                return (!from || day >= from) && (!to || day <= to);
            });
        }
        showDetailList(container, id ? sessions : sessions.slice(0, 3),
            slot => dateFormat.format(new Date(slot.starts_at)) + ' · Свободно мест: ' + slot.seats_left,
            from || to ? 'На выбранные даты сеансов пока нет.' : 'Опубликованных дат пока нет.');
        if (!id && (sessions.length > 3 || from || to)) {
            addDetailLink(container, tourId, container.parentElement.id, 'Все сеансы');
        }
    } catch {
        container.textContent = 'Сеансы не загрузились.';
    }
}

async function loadReviews(container, tourId) {
    container.textContent = 'Загружаем отзывы…';
    try {
        const reviews = await getCatalogData('/excursions/' + tourId + '/reviews' + (id ? '' : '?page_size=2'));
        showDetailList(container, reviews.items,
            review => review.rating + ' / 5' + (review.comment ? ' · ' + review.comment : ''),
            'Отзывов пока нет.');
        if (!id && reviews.total > reviews.items.length) {
            addDetailLink(container, tourId, container.parentElement.id, 'Отзывы об экскурсии');
        }
    } catch {
        container.textContent = 'Отзывы не загрузились.';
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
            if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
            return;
        }

        const params = new URLSearchParams(filters);
        params.set('page', page);
        params.set('page_size', home ? 3 : 6);
        const data = await getExcursions(params);
        const tours = await Promise.all(data.items.map(tour => getExcursion(tour.id).catch(() => tour)));
        catalog.append(...tours.map(renderTour));
        status.textContent = !catalog.childElementCount
            ? filters.size ? 'По этим фильтрам экскурсии не найдены.' : 'Опубликованных экскурсий пока нет.'
            : filters.size ? 'Найдено экскурсий: ' + data.total : '';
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
