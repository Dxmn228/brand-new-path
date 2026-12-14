import { excursionLink } from './catalog-data.js';

const heading = document.querySelector('#public-reviews-title');
const list = document.querySelector('#public-review-list');
const status = document.querySelector('#public-reviews-status');
const more = document.querySelector('#public-reviews-more');
const pageSize = 10;
let nextPage = 1;
let activeRequest;

function reviewItem(review) {
    const item = document.createElement('li');
    item.dataset.reveal = '';
    const title = document.createElement('h3');
    const excursion = document.createElement('a');
    excursion.href = excursionLink(review.excursion_id);
    excursion.textContent = review.excursion_title;
    title.append(excursion, ' · ', review.author_name);

    const rating = document.createElement('p');
    rating.className = 'public-review-rating';
    rating.textContent = 'Оценка ' + review.rating + ' из 5';
    const comment = document.createElement('p');
    comment.className = 'review-comment';
    comment.textContent = review.comment;
    item.append(title, rating, comment);
    return item;
}

async function loadPage() {
    const request = new AbortController();
    activeRequest = request;
    const focusNewItems = document.activeElement === more;
    more.disabled = true;
    status.textContent = 'Загружаем отзывы…';
    try {
        const params = new URLSearchParams({ page: nextPage, page_size: pageSize });
        const response = await fetch('/reviews?' + params, { signal: request.signal, cache: 'no-store' });
        if (!response.ok) throw new Error('HTTP ' + response.status);
        const data = await response.json();
        if (request.signal.aborted) return;
        const items = data.items.map(reviewItem);
        list.append(...items);
        more.hidden = nextPage >= data.pages;
        more.textContent = 'Показать ещё отзывы';
        nextPage++;
        status.textContent = list.childElementCount ? '' : 'Опубликованных отзывов пока нет.';
        if (focusNewItems) (items[0]?.querySelector('a') ?? heading).focus();
    } catch {
        if (request.signal.aborted) return;
        status.textContent = 'Не удалось загрузить отзывы.';
        more.textContent = 'Повторить загрузку';
        more.hidden = false;
    } finally {
        if (activeRequest === request) {
            activeRequest = null;
            more.disabled = false;
        }
    }
}

export function refreshPublicReviews() {
    activeRequest?.abort();
    nextPage = 1;
    list.replaceChildren();
    more.hidden = true;
    return loadPage();
}

more.addEventListener('click', () => {
    if (!activeRequest) loadPage();
});
