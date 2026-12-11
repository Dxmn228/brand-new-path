import { getCatalogData } from './catalog-data.js';

const sessionDate = new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow',
});

export async function getOrderSessions(tourId) {
    const sessions = await getCatalogData('/excursions/' + encodeURIComponent(tourId) + '/sessions');
    return sessions.filter(session => session.seats_left > 0);
}

export function setSessionOptions(select, sessions, seats) {
    const selected = select.value;
    const available = sessions.filter(session => session.seats_left >= seats);
    const placeholder = available.length ? 'Выберите дату и время'
        : sessions.length ? 'Нет сеансов с нужным количеством мест' : 'Нет доступных сеансов';
    select.replaceChildren(new Option(placeholder, ''), ...available.map(session =>
        new Option(sessionDate.format(new Date(session.starts_at)) + ' · мест: ' + session.seats_left, session.id)
    ));
    if (available.some(session => String(session.id) === selected)) select.value = selected;
    return available.length > 0;
}

export async function submitDemoOrder(orderType, items) {
    const token = sessionStorage.getItem('access_token');
    if (!token) throw new Error('Войдите в личный кабинет, чтобы оформить заказ.');

    const key = 'brand-new-path.checkout.' + orderType;
    const signature = JSON.stringify(items);
    const previous = JSON.parse(sessionStorage.getItem(key) || 'null');
    const checkoutId = previous?.signature === signature ? previous.id : crypto.randomUUID();
    sessionStorage.setItem(key, JSON.stringify({ signature, id: checkoutId }));

    let response;
    try {
        response = await fetch('/bookings/demo-checkout', {
            method: 'POST',
            headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
            body: JSON.stringify({ checkout_id: checkoutId, order_type: orderType, items }),
        });
    } catch {
        throw new Error('Ответ не получен. Повторите отправку, чтобы проверить заказ.');
    }

    const result = await response.json().catch(() => null);
    if (response.status === 401) throw new Error('Войдите в личный кабинет, чтобы оформить заказ.');
    if (!response.ok || !result) {
        throw new Error(typeof result?.detail === 'string' ? result.detail : 'Не удалось сохранить заказ.');
    }
    return result;
}

export function clearDemoOrder(orderType) {
    sessionStorage.removeItem('brand-new-path.checkout.' + orderType);
}
