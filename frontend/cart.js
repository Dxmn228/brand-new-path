import { readCart, writeCart } from './cart-storage.js';

const counter = document.querySelector('[data-cart-count]');
const notice = document.querySelector('.cart-notice');
let noticeTimer;

function updateCartCount(cart) {
    counter.textContent = Object.values(cart).reduce((sum, quantity) => sum + quantity, 0);
}

export function saveCart(cart) {
    if (writeCart(cart)) {
        updateCartCount(cart);
        return true;
    }

    const message = 'Для сохранения корзины разрешите сайту использовать хранилище браузера.';
    const status = document.querySelector('#cart-status');
    if (status) status.textContent = message;
    else window.alert(message);
    return false;
}

function showAddedNotice(title) {
    clearTimeout(noticeTimer);
    const titleElement = document.createElement('strong');
    titleElement.textContent = title;
    notice.replaceChildren(titleElement, 'Добавлено в корзину');
    noticeTimer = setTimeout(() => notice.replaceChildren(), 4500);
}

export function addTicket(tour) {
    const cart = readCart();
    const count = cart[tour.id] || 0;
    if (count >= 99) {
        window.alert('В корзине уже 99 билетов на эту экскурсию.');
        return;
    }
    cart[tour.id] = count + 1;
    if (saveCart(cart)) showAddedNotice(tour.title);
}

updateCartCount(readCart());
window.addEventListener('pageshow', event => {
    if (event.persisted) updateCartCount(readCart());
});

