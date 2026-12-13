import { clearReviewHistory, formatMoscowDate, loadReviewHistory, readPages, request } from './review-history.js';
import { refreshPublicReviews } from './public-reviews.js';

const status = document.querySelector('#review-status');
const signIn = document.querySelector('#review-sign-in');
const form = document.querySelector('#review-form');
const heading = document.querySelector('#review-form-title');
const bookingField = document.querySelector('#review-booking-field');
const booking = form.elements.booking_id;
const excursion = document.querySelector('#review-excursion');
const submit = form.querySelector('[type="submit"]');
const cancel = document.querySelector('#review-cancel');
const noBookings = 'У вас пока нет завершённых экскурсий, по которым можно оставить отзыв.';
let activeToken;
let loaded;
let loading;
let saving = false;
let editing;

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

async function loadReviews(message = '') {
    const token = activeToken;
    loading?.abort();
    const controller = new AbortController();
    loading = controller;
    status.textContent = 'Загружаем бронирования…';
    const [bookings, reviews] = await Promise.allSettled([
        readPages('/bookings', { reviewable: true }, token, controller.signal),
        loadReviewHistory(token, controller.signal, editReview),
    ]);
    if (controller.signal.aborted || token !== activeToken) return;
    loaded = bookings.status === 'fulfilled' && reviews.status === 'fulfilled' && reviews.value;
    booking.replaceChildren(new Option('Выберите экскурсию и дату', ''));
    if (bookings.status === 'fulfilled') {
        for (const item of bookings.value) {
            if (!item.can_review) continue;
            booking.add(new Option(item.excursion.title + ' · ' + formatMoscowDate(item.session.starts_at)
                + ' · № ' + item.id, item.id));
        }
        status.textContent = message || (booking.options.length < 2 ? noBookings : '');
    } else {
        status.textContent = bookings.reason.message;
    }
    resetForm();
}

async function save(method, path, body, message) {
    const token = activeToken;
    if (!token || saving) return;
    saving = submit.disabled = true;
    status.textContent = 'Сохраняем изменения…';
    try {
        await request(path, token, { method, body });
        refreshPublicReviews();
        if (token !== activeToken) return;
        await loadReviews(message);
        heading.focus();
    } catch (error) {
        if (token !== activeToken) return;
        if (method === 'PATCH' && error.status === 403) {
            refreshPublicReviews();
            await loadReviews(error.message);
            if (token === activeToken) heading.focus();
        } else {
            status.textContent = error.message;
        }
    } finally {
        saving = submit.disabled = false;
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
    clearReviewHistory();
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
refreshPublicReviews();
