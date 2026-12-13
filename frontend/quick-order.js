import { ticketTotal, formatPrice } from './catalog-data.js';
import { clearDemoOrder, getEligibleOrderSessions, OrderSignInRequiredError, setSessionOptions, submitDemoOrder } from './demo-order.js';

export function createQuickOrderButton(tour) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'quick-buy';
    button.textContent = 'Купить в один клик';
    button.setAttribute('aria-haspopup', 'dialog');
    button.addEventListener('click', () => openQuickOrder(tour));
    return button;
}

function createQuickOrder() {
    document.body.insertAdjacentHTML('beforeend', `
        <dialog class="quick-order" aria-labelledby="quick-order-title">
            <h1 id="quick-order-title">Быстрая покупка</h1>
            <p id="quick-order-tour"></p>
            <form id="quick-order-form" action="/bookings/demo-checkout" method="post" aria-labelledby="quick-order-title" hidden>
                <label for="quick-order-session">Дата и время (Москва)</label>
                <select id="quick-order-session" name="session_id" required></select>
                <label for="quick-order-quantity">Количество билетов</label>
                <input id="quick-order-quantity" name="seats" type="number" min="1" max="99" step="1" value="1" required>
                <p>Итого <output id="quick-order-total" for="quick-order-quantity"></output></p>
                <p>Учебная оплата без списания денег.</p>
                <button type="submit" class="quick-buy">Оплатить учебный заказ</button>
            </form>
            <p id="quick-order-status" role="status"></p>
            <form method="dialog">
                <button type="button" class="quick-order-close" data-quick-order-sign-in hidden>Войти в аккаунт</button>
                <button type="submit" class="quick-order-close" autofocus>Закрыть</button>
            </form>
        </dialog>
    `);
    const quickOrder = document.querySelector('.quick-order');
    const form = quickOrder.querySelector('#quick-order-form');
    const quantity = quickOrder.querySelector('#quick-order-quantity');
    const session = quickOrder.querySelector('#quick-order-session');
    const submit = form.querySelector('button[type="submit"]');
    const close = quickOrder.querySelector('button[autofocus]');
    const signIn = quickOrder.querySelector('[data-quick-order-sign-in]');
    const total = quickOrder.querySelector('#quick-order-total');
    const status = quickOrder.querySelector('#quick-order-status');
    let selectedTour;
    let sessions = [];
    let saving = false;
    let opening = 0;

    function updateQuickOrderTotal() {
        total.textContent = quantity.validity.valid
            ? formatPrice(ticketTotal(selectedTour, quantity.valueAsNumber))
            : '—';
    }

    async function open(tour) {
        if (quickOrder.open) return;
        const request = ++opening;
        selectedTour = tour;
        quickOrder.querySelector('#quick-order-tour').textContent = selectedTour.title;
        quantity.value = '1';
        status.textContent = 'Проверяем возможность заказа…';
        form.hidden = true;
        signIn.hidden = true;
        session.replaceChildren();
        updateQuickOrderTotal();
        quickOrder.showModal();
        try {
            const available = await getEligibleOrderSessions(selectedTour.id);
            if (!quickOrder.open || request !== opening) return;
            sessions = available;
            submit.disabled = false;
            setSessionOptions(session, sessions, 1);
            status.textContent = '';
            form.hidden = false;
            session.focus();
        } catch (error) {
            if (quickOrder.open && request === opening) showError(error);
        }
    }

    function showError(error) {
        status.textContent = error.message;
        if (error instanceof OrderSignInRequiredError) {
            form.hidden = true;
            signIn.hidden = false;
        }
    }

    signIn.addEventListener('click', () => {
        quickOrder.close();
        open_user_window();
        document.querySelector('#login-form [name="identifier"]')?.focus();
    });
    quantity.addEventListener('input', () => {
        updateQuickOrderTotal();
        if (quantity.validity.valid) {
            const available = setSessionOptions(session, sessions, quantity.valueAsNumber);
            submit.disabled = !available;
            status.textContent = available ? '' : 'Нет сеансов с таким количеством свободных мест. Уменьшите число билетов.';
        }
    });
    quickOrder.addEventListener('cancel', event => { if (saving) event.preventDefault(); });
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (saving || submit.disabled) return;
        saving = true;
        submit.disabled = close.disabled = session.disabled = quantity.disabled = true;
        status.textContent = 'Сохраняем учебный заказ…';
        try {
            const order = await submitDemoOrder('quick', [{
                session_id: Number(session.value),
                seats: quantity.valueAsNumber,
            }]);
            clearDemoOrder('quick');
            status.textContent = 'Учебный заказ № ' + order.booking_ids[0]
                + ' сохранён. Сумма — ' + formatPrice(order.total_price) + '.';
            form.hidden = true;
        } catch (error) {
            showError(error);
        } finally {
            saving = false;
            submit.disabled = close.disabled = session.disabled = quantity.disabled = false;
            (form.hidden ? (signIn.hidden ? close : signIn) : submit).focus();
        }
    });
    return open;
}

const openQuickOrder = createQuickOrder();
