import './favorites.js';
import { clearReviewHistory, loadReviewHistory } from './review-history.js';
import { clearBookingHistory, loadBookingHistory } from './booking-history.js';

const status = document.querySelector('#account-status');
const signIn = document.querySelector('#account-sign-in');
const signOut = document.querySelector('#account-sign-out');
const details = document.querySelector('#account-details');
const nameLabel = document.querySelector('#account-name-label');
const name = document.querySelector('#account-name');
const email = document.querySelector('#account-email');
const phone = document.querySelector('#account-phone');
let profileRequest;
let displayedToken;

async function showAccount({ status: sessionStatus, account }) {
    const token = sessionStorage.getItem('access_token');
    if (sessionStatus === 'signed-in' && displayedToken === token) return;
    profileRequest?.abort();
    signIn.hidden = sessionStatus !== 'guest';
    signOut.hidden = sessionStatus !== 'signed-in';
    details.hidden = true;
    if (sessionStatus !== 'signed-in' || displayedToken !== token) {
        clearReviewHistory();
        clearBookingHistory();
        for (const field of [name, email, phone]) field.textContent = '';
    }
    if (sessionStatus === 'guest') {
        displayedToken = null;
        status.textContent = 'Войдите или зарегистрируйтесь, чтобы открыть личный кабинет.';
        return;
    }
    if (sessionStatus === 'unavailable') {
        displayedToken = null;
        status.textContent = 'Не удалось проверить вход. Обновите страницу и попробуйте ещё раз.';
        return;
    }
    if (sessionStatus === 'checking') {
        displayedToken = null;
        status.textContent = 'Проверяем вход…';
        return;
    }
    const request = new AbortController();
    profileRequest = request;
    const organization = account.role === 'organization';
    if (!organization) {
        loadReviewHistory(token, request.signal);
        loadBookingHistory(token, request.signal);
    }
    const endpoint = organization ? '/organizations/me' : '/users/me';
    status.textContent = 'Загружаем данные аккаунта…';
    try {
        const response = await fetch(endpoint, {
            headers: { Authorization: 'Bearer ' + token },
            cache: 'no-store',
            signal: request.signal,
        });
        if (request.signal.aborted || sessionStorage.getItem('access_token') !== token) return;
        if (response.status === 401) {
            sessionStorage.removeItem('access_token');
            checkAuthentication();
            return;
        }
        if (!response.ok) throw new Error();
        const profile = await response.json();
        if (request.signal.aborted || sessionStorage.getItem('access_token') !== token) return;
        nameLabel.textContent = organization ? 'Название организации' : 'Имя';
        name.textContent = organization ? profile.name : profile.full_name;
        email.textContent = profile.email;
        phone.textContent = profile.phone;
        displayedToken = token;
        details.hidden = false;
        status.textContent = '';
    } catch {
        if (!request.signal.aborted) status.textContent = 'Не удалось загрузить данные аккаунта.';
    }
}

signIn.addEventListener('click', () => {
    open_user_window();
    document.querySelector('#login-form [name="identifier"]')?.focus();
});
signOut.addEventListener('click', async () => {
    sessionStorage.removeItem('access_token');
    await checkAuthentication();
    signIn.focus();
});
document.addEventListener('account-state', event => showAccount(event.detail));
showAccount(getAccountState());

