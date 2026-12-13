import { excursionLink } from './catalog-data.js';

const history = document.querySelector('#my-reviews');
const historyStatus = document.querySelector('#review-list-status');
const list = document.querySelector('#review-list');
const date = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow' });

export function formatMoscowDate(value) {
    return date.format(new Date(value));
}

export async function request(path, token, { method = 'GET', body, signal } = {}) {
    const headers = { Authorization: 'Bearer ' + token };
    if (body) headers['Content-Type'] = 'application/json';
    const response = await fetch(path, { method, headers, body: body && JSON.stringify(body), signal, cache: 'no-store' });
    const result = await response.json().catch(() => null);
    if (response.ok && result) return result;
    if (response.status === 401 && sessionStorage.getItem('access_token') === token) {
        sessionStorage.removeItem('access_token');
        checkAuthentication();
    }
    const error = new Error(typeof result?.detail === 'string' ? result.detail : 'Не удалось получить ответ сервера. Попробуйте ещё раз.');
    error.status = response.status;
    throw error;
}

export async function readPages(path, filters, token, signal) {
    const params = new URLSearchParams({ ...filters, page_size: 50 });
    const items = [];
    for (let page = 1; ; page++) {
        params.set('page', page);
        const result = await request(path + '?' + params, token, { signal });
        items.push(...result.items);
        if (page >= result.pages) return items;
    }
}

function reviewCard(review, onEdit) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = excursionLink(review.excursion_id);
    link.textContent = review.excursion.title;
    const rating = document.createElement('p');
    rating.textContent = review.rating + ' из 5 · ' + formatMoscowDate(review.created_at);
    const comment = document.createElement('p');
    comment.className = 'review-comment';
    comment.textContent = review.comment;

    item.append(link, rating);
    if (review.is_hidden) {
        const label = document.createElement('strong');
        label.className = 'review-hidden';
        label.textContent = 'Скрыт администратором';
        item.append(label);
    }
    item.append(comment);
    if (onEdit && !review.is_hidden) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'review-secondary';
        button.textContent = 'Редактировать';
        button.addEventListener('click', () => onEdit(review));
        item.append(button);
    }
    return item;
}

export function clearReviewHistory() {
    history.hidden = true;
    historyStatus.textContent = '';
    list.replaceChildren();
}

export async function loadReviewHistory(token, signal, onEdit) {
    history.hidden = false;
    historyStatus.textContent = 'Загружаем отзывы…';
    try {
        const reviews = await readPages('/users/me/reviews', {}, token, signal);
        if (signal.aborted || sessionStorage.getItem('access_token') !== token) return false;
        list.replaceChildren(...reviews.map(review => reviewCard(review, onEdit)));
        historyStatus.textContent = reviews.length ? '' : 'Вы ещё не оставляли отзывы.';
        return true;
    } catch (error) {
        if (!signal.aborted) {
            list.replaceChildren();
            historyStatus.textContent = error.message;
        }
        return false;
    }
}
