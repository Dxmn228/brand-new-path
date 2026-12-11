import { excursionLink } from './catalog-data.js';

const status = document.querySelector('#review-status');
const signIn = document.querySelector('#review-sign-in');
const form = document.querySelector('#review-form');
const heading = document.querySelector('#review-form-title');
const bookingField = document.querySelector('#review-booking-field');
const booking = form.elements.booking_id;
const excursion = document.querySelector('#review-excursion');
const submit = form.querySelector('[type="submit"]');
const cancel = document.querySelector('#review-cancel');
const history = document.querySelector('#my-reviews');
const historyStatus = document.querySelector('#review-list-status');
const list = document.querySelector('#review-list');
const date = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow' });
const noBookings = 'У вас пока нет завершённых экскурсий, по которым можно оставить отзыв.';
let activeToken;
let loaded;
let loading;
let saving = false;
let editing;

async function request(path, token, { method = 'GET', body, signal } = {}) {
    const headers = { Authorization: 'Bearer ' + token };
    if (body) headers['Content-Type'] = 'application/json';
    const response = await fetch(path, { method, headers, body: body && JSON.stringify(body), signal, cache: 'no-store' });
    if (response.status === 204) return null;
    const result = await response.json().catch(() => null);
    if (response.ok && result) return result;
    if (response.status === 401 && sessionStorage.getItem('access_token') === token) {
        sessionStorage.removeItem('access_token');
        checkAuthentication();
    }
    throw new Error(typeof result?.detail === 'string' ? result.detail : 'Не удалось получить ответ сервера. Попробуйте ещё раз.');
}

async function readPages(path, filters, token, signal) {
    const params = new URLSearchParams({ ...filters, page_size: 50 });
    const items = [];
    for (let page = 1; ; page++) {
        params.set('page', page);
        const result = await request(path + '?' + params, token, { signal });
        items.push(...result.items);
        if (page >= result.pages) return items;
    }
}

function resetForm() {
    editing = null;
    form.reset();
    bookingField.hidden = false;
    excursion.hidden = cancel.hidden = true;
    booking.disabled = false;
    heading.textContent = 'Написать отзыв';
    submit.textContent = 'Опубликовать отзыв';
    form.hidden = booking.options.length < 2;
}

function editReview(review) {
    if (saving) return;
    editing = review;
    status.textContent = '';
    heading.textContent = 'Редактировать отзыв';
    submit.textContent = 'Сохранить изменения';
    bookingField.hidden = booking.disabled = true;
    excursion.textContent = review.excursion.title;
    excursion.hidden = cancel.hidden = form.hidden = false;
    form.elements.rating.value = String(review.rating);
    form.elements.comment.value = review.comment;
    heading.focus();
}

function reviewCard(review) {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = excursionLink(review.excursion_id);
    link.textContent = review.excursion.title;
    const rating = document.createElement('p');
    rating.textContent = review.rating + ' из 5 · ' + date.format(new Date(review.created_at));
    const comment = document.createElement('p');
    comment.className = 'review-comment';
    comment.textContent = review.comment;
    const actions = document.createElement('div');
    actions.className = 'review-actions';
    for (const [label, action] of [
        ['Редактировать', () => editReview(review)],
        ['Удалить', () => deleteReview(review)],
    ]) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'review-secondary';
        button.textContent = label;
        button.addEventListener('click', action);
        actions.append(button);
    }
    item.append(link, rating, comment, actions);
    return item;
}

async function loadReviews(message = '') {
    const token = activeToken;
    loading?.abort();
    const controller = new AbortController();
    loading = controller;
    status.textContent = 'Загружаем бронирования…';
    historyStatus.textContent = 'Загружаем отзывы…';
    const [bookings, reviews] = await Promise.allSettled([
        readPages('/bookings', { reviewable: true }, token, controller.signal),
        readPages('/users/me/reviews', {}, token, controller.signal),
    ]);
    if (controller.signal.aborted || token !== activeToken) return;
    loaded = bookings.status === 'fulfilled' && reviews.status === 'fulfilled';
    booking.replaceChildren(new Option('Выберите экскурсию и дату', ''));
    if (bookings.status === 'fulfilled') {
        for (const item of bookings.value) {
            if (!item.can_review) continue;
            booking.add(new Option(item.excursion.title + ' · ' + date.format(new Date(item.session.starts_at))
                + ' · № ' + item.id, item.id));
        }
        status.textContent = message || (booking.options.length < 2 ? noBookings : '');
    } else {
        status.textContent = bookings.reason.message;
    }
    resetForm();
    if (reviews.status === 'fulfilled') {
        list.replaceChildren(...reviews.value.map(reviewCard));
        historyStatus.textContent = reviews.value.length ? '' : 'Вы ещё не оставляли отзывы.';
    } else {
        historyStatus.textContent = reviews.reason.message;
    }
}

async function save(method, path, body, message) {
    const token = activeToken;
    if (!token || saving) return;
    saving = submit.disabled = true;
    status.textContent = 'Сохраняем изменения…';
    try {
        await request(path, token, { method, body });
        if (token !== activeToken) return;
        await loadReviews(message);
        heading.focus();
    } catch (error) {
        if (token === activeToken) status.textContent = error.message;
    } finally {
        saving = submit.disabled = false;
    }
}

function deleteReview(review) {
    if (!saving && window.confirm('Удалить отзыв об экскурсии «' + review.excursion.title + '»?')) {
        save('DELETE', '/reviews/' + review.id, null, 'Отзыв удалён.');
    }
}

form.elements.comment.addEventListener('input', () => form.elements.comment.setCustomValidity(''));
form.addEventListener('submit', event => {
    event.preventDefault();
    const comment = form.elements.comment.value.trim();
    if (!comment) {
        form.elements.comment.setCustomValidity('Напишите текст отзыва.');
        form.reportValidity();
        return;
    }
    const body = { rating: Number(form.elements.rating.value), comment };
    if (editing) {
        save('PATCH', '/reviews/' + editing.id, body, 'Отзыв обновлён.');
    } else {
        body.booking_id = Number(booking.value);
        save('POST', '/reviews', body, 'Отзыв опубликован.');
    }
});
cancel.addEventListener('click', () => {
    if (saving) return;
    resetForm();
    status.textContent = form.hidden ? noBookings : '';
    heading.focus();
});
signIn.addEventListener('click', () => {
    open_user_window();
    document.querySelector('#login-form [name="identifier"]')?.focus();
});

function showForAccount({ status: accountStatus, account }) {
    const token = accountStatus === 'signed-in' && account.role === 'user' ? sessionStorage.getItem('access_token') : null;
    if (token && token === activeToken && (loaded || saving)) return;
    loading?.abort();
    activeToken = token;
    loaded = false;
    form.hidden = true;
    list.replaceChildren();
    history.hidden = !token;
    signIn.hidden = accountStatus !== 'guest';
    if (token) loadReviews();
    else {
        status.textContent = {
            guest: 'Войдите в аккаунт покупателя, чтобы оставить отзыв.',
            checking: 'Проверяем вход…',
            unavailable: 'Не удалось проверить вход. Попробуйте обновить страницу.',
            'signed-in': 'Отзывы могут оставлять покупатели экскурсий.',
        }[accountStatus];
    }
}

document.addEventListener('account-state', event => showForAccount(event.detail));
showForAccount(getAccountState());
