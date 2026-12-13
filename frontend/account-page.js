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
const editor = document.querySelector('#account-editor');
const form = document.querySelector('#account-edit-form');
const fields = form.elements;
const submit = form.querySelector('[type="submit"]');
const editStatus = document.querySelector('#account-edit-status');
const editNameLabel = document.querySelector('#account-edit-name-label');
let profileRequest;
let displayedToken;
let profileState;

function clearPasswords() {
    for (const field of [fields.current_password, fields.password, fields.password_confirm]) field.value = '';
    fields.name.setCustomValidity('');
    fields.password_confirm.setCustomValidity('');
}

function renderProfile(profile, organization) {
    const displayName = organization ? profile.name : profile.full_name;
    nameLabel.textContent = organization ? 'Название организации' : 'Имя';
    editNameLabel.textContent = organization ? 'Название организации' : 'Имя аккаунта';
    fields.name.maxLength = organization ? 200 : 120;
    fields.name.autocomplete = organization ? 'organization' : 'name';
    name.textContent = fields.name.value = displayName;
    email.textContent = fields.email.value = profile.email;
    phone.textContent = fields.phone.value = profile.phone;
}

async function showAccount({ status: sessionStatus, account }) {
    const token = sessionStorage.getItem('access_token');
    if (sessionStatus === 'signed-in' && displayedToken === token) return;
    profileRequest?.abort();
    profileState = null;
    editor.open = false;
    editor.hidden = true;
    form.reset();
    clearPasswords();
    editStatus.textContent = '';
    submit.disabled = false;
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
        renderProfile(profile, organization);
        profileState = { profile, endpoint, organization, token, signal: request.signal };
        editor.hidden = false;
        displayedToken = token;
        details.hidden = false;
        status.textContent = '';
    } catch {
        if (!request.signal.aborted) status.textContent = 'Не удалось загрузить данные аккаунта.';
    }
}

editor.addEventListener('toggle', () => { if (!editor.open) clearPasswords(); });
fields.name.addEventListener('input', () => fields.name.setCustomValidity(''));
for (const field of [fields.password, fields.password_confirm]) {
    field.addEventListener('input', () => fields.password_confirm.setCustomValidity(''));
}

form.addEventListener('submit', async event => {
    event.preventDefault();
    const state = profileState;
    if (!state || submit.disabled) return;
    const nameKey = state.organization ? 'name' : 'full_name';
    const displayName = fields.name.value.trim();
    fields.name.setCustomValidity(displayName ? '' : 'Введите имя аккаунта.');
    fields.password_confirm.setCustomValidity(
        fields.password.value === fields.password_confirm.value ? '' : 'Новые пароли не совпадают.',
    );
    if (!form.reportValidity()) return;

    const changes = {};
    for (const [field, value] of [[nameKey, displayName], ['email', fields.email.value], ['phone', fields.phone.value]]) {
        if (state.profile[field] !== value) changes[field] = value;
    }
    if (fields.password.value) {
        changes.password = fields.password.value;
        changes.password_confirm = fields.password_confirm.value;
    }
    if (!Object.keys(changes).length) {
        editStatus.textContent = 'Изменений нет.';
        clearPasswords();
        return;
    }
    changes.current_password = fields.current_password.value;
    submit.disabled = true;
    editStatus.textContent = 'Сохраняем изменения…';
    try {
        const response = await fetch(state.endpoint, {
            method: 'PATCH',
            headers: { Authorization: 'Bearer ' + state.token, 'Content-Type': 'application/json' },
            body: JSON.stringify(changes),
            signal: state.signal,
            cache: 'no-store',
        });
        if (state !== profileState || sessionStorage.getItem('access_token') !== state.token) return;
        if (response.status === 401) {
            sessionStorage.removeItem('access_token');
            checkAuthentication();
            return;
        }
        const result = await response.json().catch(() => null);
        if (state !== profileState || sessionStorage.getItem('access_token') !== state.token) return;
        if (!response.ok || !result) {
            const detail = result?.detail;
            throw new Error(typeof detail === 'string' ? detail :
                Array.isArray(detail) ? detail.map(error => error.msg).join(' ') : 'Не удалось сохранить изменения.');
        }
        state.profile = result;
        renderProfile(result, state.organization);
        clearPasswords();
        editStatus.textContent = 'Данные аккаунта обновлены.';
    } catch (error) {
        if (state !== profileState || state.signal.aborted) return;
        fields.current_password.value = '';
        fields.current_password.focus();
        editStatus.textContent = error instanceof TypeError ? 'Не удалось связаться с сервером.' : error.message;
    } finally {
        if (state === profileState) submit.disabled = false;
    }
});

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

