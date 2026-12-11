import { readCart, setCartAccount, writeCart } from './cart-storage.js';
import { getEligibleOrderSessions, requireOrderAccount } from './demo-order.js';

const counter = document.querySelector('[data-cart-count]');
const notice = document.querySelector('.cart-notice');
let noticeTimer;
let noticeToken;

function updateCartCount(cart) {
    if (counter) counter.textContent = Object.values(cart).reduce((sum, quantity) => sum + quantity, 0);
}

export async function refreshCartAccount() {
    const token = sessionStorage.getItem('access_token');
    try {
        const account = await requireOrderAccount();
        setCartAccount(account);
        return account;
    } catch (error) {
        if (sessionStorage.getItem('access_token') === token) setCartAccount(null);
        if (noticeToken === token) clearAddedNotice();
        throw error;
    } finally {
        if (noticeToken && noticeToken !== sessionStorage.getItem('access_token')) clearAddedNotice();
        updateCartCount(readCart());
    }
}

export function saveCart(cart) {
    if (writeCart(cart)) {
        updateCartCount(readCart());
        return true;
    }

    const message = 'Для сохранения корзины разрешите сайту использовать хранилище браузера.';
    const status = document.querySelector('#cart-status');
    if (status) status.textContent = message;
    else window.alert(message);
    return false;
}

function clearAddedNotice() {
    clearTimeout(noticeTimer);
    noticeToken = null;
    notice?.replaceChildren();
}

function showAddedNotice(title, token) {
    clearAddedNotice();
    const titleElement = document.createElement('strong');
    titleElement.textContent = title;
    noticeToken = token;
    notice.replaceChildren(titleElement, 'Добавлено в корзину');
    noticeTimer = setTimeout(clearAddedNotice, 4500);
}

export async function addTicket(tour, verifiedAccount) {
    const account = verifiedAccount ?? await refreshCartAccount();
    const sessions = await getEligibleOrderSessions(tour.id, account);
    const cart = readCart();
    const count = (cart[tour.id] ?? 0) + (tour.slug ? cart[tour.slug] ?? 0 : 0);
    if (count >= 99) {
        throw new Error('В корзине уже достигнут лимит билетов на эту экскурсию.');
    }
    if (!sessions.some(session => session.seats_left >= count + 1)) {
        throw new Error('Нет сеанса, на котором хватит мест для ' + (count + 1) + ' билетов.');
    }
    if (tour.slug) delete cart[tour.slug];
    cart[tour.id] = count + 1;
    const saved = saveCart(cart);
    if (saved && notice && readCart()[tour.id] === count + 1) showAddedNotice(tour.title, account.token);
    return saved;
}

function syncCartCount() {
    refreshCartAccount().catch(() => {});
}

syncCartCount();
document.addEventListener('account-login', syncCartCount);
document.addEventListener('account-state', event => {
    if (event.detail.status !== 'guest') return;
    setCartAccount(null);
    clearAddedNotice();
    updateCartCount(readCart());
});
window.addEventListener('focus', syncCartCount);
window.addEventListener('pageshow', event => { if (event.persisted) syncCartCount(); });

