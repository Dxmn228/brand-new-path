import { ticketTotal, formatPrice } from './catalog-data.js';
import { clearDemoOrder, getOrderSessions, setSessionOptions, submitDemoOrder } from './demo-order.js';

const quickOrder = document.querySelector('.quick-order');
if (quickOrder) {
    const form = quickOrder.querySelector('#quick-order-form');
    const quantity = quickOrder.querySelector('#quick-order-quantity');
    const session = quickOrder.querySelector('#quick-order-session');
    const submit = form.querySelector('button[type="submit"]');
    const close = quickOrder.querySelector('.quick-order-close');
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

    document.addEventListener('quick-order', async event => {
        if (quickOrder.open) return;
        const request = ++opening;
        selectedTour = event.detail;
        quickOrder.querySelector('#quick-order-tour').textContent = selectedTour.title;
        quantity.value = '1';
        status.textContent = 'Загружаем сеансы…';
        form.hidden = true;
        session.replaceChildren();
        updateQuickOrderTotal();
        quickOrder.showModal();
        try {
            const available = await getOrderSessions(selectedTour.id);
            if (!quickOrder.open || request !== opening) return;
            sessions = available;
            if (!sessions.length) {
                status.textContent = 'У этой экскурсии пока нет доступных сеансов.';
                return;
            }
            setSessionOptions(session, sessions, 1);
            status.textContent = '';
            form.hidden = false;
            session.focus();
        } catch (error) {
            if (quickOrder.open && request === opening) status.textContent = error.message;
        }
    });
    quantity.addEventListener('input', () => {
        updateQuickOrderTotal();
        if (quantity.validity.valid) setSessionOptions(session, sessions, quantity.valueAsNumber);
    });
    quickOrder.addEventListener('cancel', event => { if (saving) event.preventDefault(); });
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (saving) return;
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
            status.textContent = error.message;
        } finally {
            saving = false;
            submit.disabled = close.disabled = session.disabled = quantity.disabled = false;
            (form.hidden ? close : submit).focus();
        }
    });
}
