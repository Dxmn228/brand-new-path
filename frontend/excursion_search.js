import { excursionLink } from './catalog-data.js';

const form = document.getElementById('excursion-search-form');
const field = form.elements.q;
const status = document.getElementById('excursion-search-status');
const results = document.getElementById('excursion-search-results');
const priceFormat = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' });
let activeSearch;

function createResult(excursion) {
    const item = document.createElement('li');
    const title = document.createElement('a');
    const price = document.createElement('span');

    title.textContent = excursion.title;
    title.href = excursionLink(excursion.id);
    price.textContent = priceFormat.format(Number(excursion.price));
    item.append(title, price);
    return item;
}

function createPlaceResult(place) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    const kind = document.createElement('span');
    link.textContent = place.title;
    link.href = 'place.html?' + new URLSearchParams({ slug: place.slug });
    kind.textContent = 'Место';
    item.append(link, kind);
    return item;
}

async function search(path, params, signal) {
    const response = await fetch(path + '?' + params, { signal });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.json();
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    activeSearch?.abort();
    results.replaceChildren();
    results.hidden = true;

    const query = field.value.trim().replace(/\s+/g, ' ');
    if (!query) {
        status.textContent = 'Введите название экскурсии или места.';
        field.focus();
        return;
    }

    const request = new AbortController();
    activeSearch = request;
    status.textContent = 'Ищем экскурсии и места…';

    try {
        const [excursionResult, placeResult] = await Promise.allSettled([
            search('/excursions', new URLSearchParams({ q: query, title_only: 'true' }), request.signal),
            search('/places', new URLSearchParams({ q: query }), request.signal),
        ]);
        if (request.signal.aborted) return;
        if (excursionResult.status === 'rejected' && placeResult.status === 'rejected') throw excursionResult.reason;
        const excursions = excursionResult.status === 'fulfilled' ? excursionResult.value.items : [];
        const places = placeResult.status === 'fulfilled' ? placeResult.value : [];

        results.replaceChildren(...excursions.map(createResult), ...places.map(createPlaceResult));
        results.hidden = !results.childElementCount;
        status.textContent = results.hidden ? 'По этому названию ничего не найдено.'
            : `Показано экскурсий: ${excursions.length}, мест: ${places.length}.`;
        if (excursionResult.status === 'rejected') status.textContent += ' Поиск экскурсий временно недоступен.';
        if (placeResult.status === 'rejected') status.textContent += ' Поиск мест временно недоступен.';
    } catch {
        if (!request.signal.aborted) {
            status.textContent = 'Не удалось загрузить результаты поиска.';
        }
    }
});

