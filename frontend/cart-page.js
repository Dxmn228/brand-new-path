import { assetUrl, excursionLink, formatPrice, getExcursion, getExcursions, ticketTotal } from './catalog-data.js';
import { readCart } from './cart-storage.js';
import { saveCart } from './cart.js';
import { clearDemoOrder, getOrderSessions, setSessionOptions, submitDemoOrder } from './demo-order.js';

const list = document.querySelector('#cart-items');
const checkout = document.querySelector('#cart-checkout');
const status = document.querySelector('#cart-status');
const chooseTours = document.querySelector('.cart-panel > a');
const template = document.querySelector('#cart-row');
const sessionFields = document.querySelector('#cart-sessions');
const submit = checkout.querySelector('button[type="submit"]');
const tours = new Map();
const sessions = new Map();
let saving = false;

function cartTotal(cart) {
    return Object.entries(cart).reduce((sum, [id, quantity]) => {
        const tour = tours.get(id);
        return sum + (tour ? ticketTotal(tour, quantity) : 0);
    }, 0);
}

function render(message = '') {
    const cart = readCart();
    const active = document.activeElement;
    const focusedId = active.closest('[data-tour]')?.dataset.tour;
    const action = active.dataset.action;
    const rows = [];
    let unavailable = false;

    for (const [id, count] of Object.entries(cart)) {
        const tour = tours.get(id);
        const row = template.content.firstElementChild.cloneNode(true);
        row.dataset.tour = id;
        const link = row.querySelector('a');
        link.textContent = tour?.title ?? 'Экскурсия недоступна';
        if (tour) link.href = excursionLink(tour.id);
        const image = row.querySelector('img');
        const source = assetUrl(tour?.cover_url ?? tour?.photos?.[0]?.url);
        image.hidden = !source;
        if (source) {
            image.src = source;
            image.addEventListener('error', () => { image.hidden = true; }, { once: true });
        }
        row.querySelector('.unit-price').textContent = tour ? formatPrice(tour.price) + ' за билет' : '';
        row.querySelector('.quantity').textContent = count;
        row.querySelector('.subtotal').textContent = tour ? formatPrice(ticketTotal(tour, count)) : '—';
        for (const button of row.querySelectorAll('button')) {
            button.setAttribute('aria-label', button.title + ' — ' + link.textContent);
            button.disabled = (button.dataset.action === 'minus' && count === 1)
                || (button.dataset.action === 'plus' && (!tour || count === 99));
        }
        unavailable ||= !tour;
        rows.push(row);
    }

    const total = cartTotal(cart);
    list.replaceChildren(...rows);
    const bookable = renderSessions(cart);
    checkout.hidden = !rows.length || unavailable;
    submit.disabled = !bookable;
    document.querySelector('#cart-total').textContent = formatPrice(total);
    status.textContent = message || (unavailable ? 'Удалите недоступные экскурсии, чтобы оформить заказ.'
        : !rows.length ? 'Корзина пока пуста.'
            : !bookable ? 'Для одной или нескольких экскурсий нет подходящих сеансов.' : '');
    if (focusedId) {
        const row = rows.find(item => item.dataset.tour === focusedId);
        const next = row?.querySelector('[data-action="' + action + '"]:enabled')
            || row?.querySelector('button:enabled') || list.querySelector('a[href]') || chooseTours;
        next.focus();
    }
}

function renderSessions(cart) {
    const selected = new Map(Array.from(sessionFields.querySelectorAll('select'), field => [field.name, field.value]));
    sessionFields.querySelectorAll('.order-session-field').forEach(field => field.remove());
    let bookable = true;
    for (const [id, seats] of Object.entries(cart)) {
        const tour = tours.get(id);
        if (!tour) continue;
        const field = document.createElement('label');
        field.className = 'order-session-field';
        field.textContent = tour.title;
        const select = document.createElement('select');
        select.name = id;
        select.required = true;
        if (!setSessionOptions(select, sessions.get(id) ?? [], seats)) bookable = false;
        select.value = selected.get(id) ?? '';
        if (select.selectedIndex === -1) select.selectedIndex = 0;
        field.append(select);
        sessionFields.append(field);
    }
    return bookable;
}

async function loadCart() {
    tours.clear();
    sessions.clear();
    const cart = readCart();
    const keys = Object.keys(cart);
    const legacy = keys.filter(id => !/^\d+$/.test(id));
    status.textContent = keys.length ? 'Загружаем экскурсии…' : '';
    checkout.hidden = true;

    try {
        if (legacy.length) {
            const params = new URLSearchParams();
            for (const slug of legacy) params.append('slug', slug);
            const data = await getExcursions(params);
            for (const tour of data.items) {
                const id = String(tour.id);
                cart[id] = Math.min(99, (cart[id] || 0) + cart[tour.slug]);
                delete cart[tour.slug];
            }
            if (!saveCart(cart)) return;
        }
        const ids = Object.keys(cart).filter(id => /^\d+$/.test(id));
        const data = await Promise.all(ids.map(id => getExcursion(id).catch(error => {
            if (error.status === 404) return null;
            throw error;
        })));
        for (const tour of data) if (tour) tours.set(String(tour.id), tour);
        try {
            const slots = await Promise.all([...tours.keys()].map(async id => [id, await getOrderSessions(id)]));
            for (const [id, available] of slots) sessions.set(id, available);
            render();
        } catch (error) {
            render(error.message);
        }
    } catch (error) {
        list.replaceChildren();
        status.textContent = error.message;
    }
}

list.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button || saving) return;
    const id = button.closest('[data-tour]').dataset.tour;
    const cart = readCart();
    const action = button.dataset.action;
    if (action === 'remove') delete cart[id];
    else cart[id] = Math.min(99, Math.max(1, cart[id] + (action === 'plus' ? 1 : -1)));
    if (saveCart(cart)) render();
});
checkout.addEventListener('submit', async event => {
    event.preventDefault();
    if (saving || submit.disabled) return;
    const cart = readCart();
    const items = Array.from(sessionFields.querySelectorAll('select'), field => ({
        session_id: Number(field.value),
        seats: cart[field.name],
    }));
    saving = true;
    submit.disabled = true;
    sessionFields.disabled = true;
    status.textContent = 'Сохраняем учебный заказ…';
    try {
        const order = await submitDemoOrder('cart', items);
        const receipt = 'Учебная оплата прошла успешно. Бронирования № '
            + order.booking_ids.join(', ') + '. Сумма — ' + formatPrice(order.total_price) + '.';
        if (saveCart({})) {
            clearDemoOrder('cart');
            render(receipt);
            chooseTours.focus();
        } else {
            status.textContent = receipt + ' Не удалось очистить корзину.';
        }
    } catch (error) {
        status.textContent = error.message;
    } finally {
        saving = false;
        submit.disabled = false;
        sessionFields.disabled = false;
        if (!checkout.hidden) submit.focus();
    }
});
loadCart();
window.addEventListener('pageshow', event => { if (event.persisted) loadCart(); });
