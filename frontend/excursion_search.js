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

form.addEventListener('submit', async event => {
    event.preventDefault();
    activeSearch?.abort();
    results.replaceChildren();
    results.hidden = true;

    const query = field.value.trim().replace(/\s+/g, ' ');
    if (!query) {
        status.textContent = 'Введите название экскурсии.';
        field.focus();
        return;
    }

    const request = new AbortController();
    activeSearch = request;
    status.textContent = 'Ищем экскурсии…';

    try {
        const params = new URLSearchParams({ q: query, title_only: 'true' });
        const response = await fetch('/excursions?' + params, { signal: request.signal });
        if (!response.ok) throw new Error('HTTP ' + response.status);
        const { items, total } = await response.json();
        if (request.signal.aborted) return;

        results.replaceChildren(...items.map(createResult));
        results.hidden = items.length === 0;
        if (!items.length) {
            status.textContent = 'Экскурсии с таким названием не найдены.';
        } else if (items.length < total) {
            status.textContent = `Показано ${items.length} из ${total}. Уточните название экскурсии.`;
        } else {
            status.textContent = `Найдено экскурсий: ${total}.`;
        }
    } catch {
        if (!request.signal.aborted) {
            status.textContent = 'Не удалось загрузить результаты поиска.';
        }
    }
});

