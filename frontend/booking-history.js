import { excursionLink, formatPrice } from './catalog-data.js';
import { formatMoscowDate, request } from './review-history.js';

const section = document.querySelector('#account-bookings');
const status = document.querySelector('#booking-history-status');
const results = document.querySelector('#booking-history-results');
const rows = document.querySelector('#booking-history-rows');
const more = document.querySelector('#booking-history-more');
const bookingLabels = {
    pending: 'Ожидает подтверждения', confirmed: 'Подтверждено',
    cancelled: 'Отменено', completed: 'Завершено',
};
const paymentLabels = { unpaid: 'Не оплачено', paid: 'Оплачено', refunded: 'Возврат' };
let history;

function bookingRow(booking) {
    const row = document.createElement('tr');
    const heading = document.createElement('th');
    heading.scope = 'row';
    const link = document.createElement('a');
    link.href = excursionLink(booking.excursion.id);
    link.textContent = booking.excursion.title;
    const number = document.createElement('small');
    number.textContent = 'Бронь №' + booking.id;
    heading.append(link, number);
    row.append(heading);
    const ended = booking.ended_at && Date.parse(booking.ended_at) <= Date.now();
    const label = booking.status === 'confirmed' && ended ? 'Завершено' : bookingLabels[booking.status];
    for (const value of [
        formatMoscowDate(booking.session.starts_at),
        booking.seats,
        booking.status !== 'cancelled' && booking.session.status === 'cancelled' ? 'Сеанс отменён' : label,
        paymentLabels[booking.payment_status],
        formatPrice(booking.total_price),
    ]) {
        const cell = document.createElement('td');
        cell.textContent = value ?? '—';
        row.append(cell);
    }
    return row;
}

async function loadPage(state) {
    more.disabled = true;
    status.textContent = 'Загружаем бронирования…';
    try {
        const params = new URLSearchParams({ page: state.page, page_size: 10 });
        const data = await request('/bookings?' + params, state.token, { signal: state.signal });
        if (state !== history || state.signal.aborted) return;
        const newRows = data.items.map(bookingRow);
        const moveFocus = !more.hidden && document.activeElement === more;
        rows.append(...newRows);
        results.hidden = !rows.childElementCount;
        more.hidden = state.page >= data.pages;
        more.textContent = 'Показать ещё';
        status.textContent = results.hidden ? 'У вас пока нет бронирований.' : '';
        state.page++;
        if (moveFocus) (newRows[0]?.querySelector('a') ?? results).focus();
    } catch (error) {
        if (state !== history || state.signal.aborted) return;
        status.textContent = error instanceof TypeError ? 'Не удалось загрузить бронирования.' : error.message;
        more.textContent = 'Повторить загрузку';
        more.hidden = false;
    } finally {
        if (state === history) more.disabled = false;
    }
}

export function clearBookingHistory() {
    history = null;
    section.hidden = results.hidden = more.hidden = true;
    rows.replaceChildren();
    status.textContent = '';
}

export function loadBookingHistory(token, signal) {
    clearBookingHistory();
    history = { token, signal, page: 1 };
    section.hidden = false;
    return loadPage(history);
}

more.addEventListener('click', () => {
    if (history && !more.disabled) loadPage(history);
});
