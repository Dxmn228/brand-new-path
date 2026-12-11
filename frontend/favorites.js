import { excursionLink, formatPrice } from './catalog-data.js';

const accountSection = document.querySelector('#account-favorites');
const accountList = document.querySelector('#favorite-tours');
const status = document.querySelector('#favorite-status');
const buttons = new Map();
let favorites = new Map();
let activeToken;
let load;
let loaded = false;
const pending = new Set();

function setButton(button, selected) {
    button.setAttribute('aria-pressed', String(selected));
    button.firstElementChild.textContent = selected ? '★' : '☆';
}

function renderFavorites(message = '') {
    for (const [id, button] of buttons) setButton(button, favorites.has(id));
    if (accountSection) {
        accountSection.hidden = !activeToken;
        accountList.replaceChildren(...Array.from(favorites.values(), favoriteRow));
    }
    if (status) {
        status.textContent = message || (accountSection && loaded && !favorites.size
            ? 'У вас пока нет избранных экскурсий.' : '');
    }
}

async function favoriteRequest(path, token, options = {}) {
    const response = await fetch(path, {
        ...options,
        headers: { Authorization: 'Bearer ' + token },
        cache: 'no-store',
    });
    if (response.status === 204) return;
    const data = await response.json().catch(() => null);
    if (response.ok && data) return data;
    if (response.status === 401 && sessionStorage.getItem('access_token') === token) {
        sessionStorage.removeItem('access_token');
        checkAuthentication();
    }
    throw new Error(typeof data?.detail === 'string' && response.status !== 401
        ? data.detail
        : response.status === 401 ? 'Войдите в аккаунт, чтобы изменить избранное.'
            : 'Не удалось обновить избранное. Попробуйте ещё раз.');
}

function loadFavorites() {
    if (load) return load.promise;
    const token = activeToken;
    const controller = new AbortController();
    const request = { controller };
    load = request;
    request.promise = (async () => {
        const items = new Map();
        try {
            for (let page = 1; ; page++) {
                const result = await favoriteRequest('/favorites?page_size=100&page=' + page, token, { signal: controller.signal });
                for (const item of result.items) items.set(item.excursion_id, item.excursion);
                if (page >= result.pages) break;
            }
            if (controller.signal.aborted || token !== activeToken || token !== sessionStorage.getItem('access_token')) return false;
            favorites = items;
            loaded = true;
            renderFavorites();
            return true;
        } catch (error) {
            if (!controller.signal.aborted && token === activeToken) renderFavorites(error.message);
            return false;
        } finally {
            if (load === request) load = null;
        }
    })();
    return request.promise;
}

async function toggleFavorite(tour, button, feedback = status) {
    const accountState = getAccountState();
    const storedToken = sessionStorage.getItem('access_token');
    if (!storedToken || accountState.status === 'guest') {
        open_user_window();
        document.querySelector('#login-form [name="identifier"]')?.focus();
        return;
    }
    if (!activeToken || activeToken !== storedToken) {
        feedback.textContent = accountState.status === 'signed-in'
            ? 'Избранное доступно в аккаунте покупателя.'
            : 'Дождитесь проверки входа или обновите страницу.';
        return;
    }
    if (pending.has(tour.id)) return;
    const token = activeToken;
    pending.add(tour.id);
    button.setAttribute('aria-disabled', 'true');
    feedback.textContent = '';
    try {
        if ((!loaded || load) && !await loadFavorites()) return;
        if (token !== activeToken || token !== sessionStorage.getItem('access_token')) return;
        const removing = favorites.has(tour.id);
        await favoriteRequest('/favorites/' + tour.id, token, { method: removing ? 'DELETE' : 'POST' });
        if (token !== activeToken || token !== sessionStorage.getItem('access_token')) return;
        if (removing) favorites.delete(tour.id);
        else favorites.set(tour.id, tour);
        renderFavorites(removing ? 'Экскурсия удалена из избранного.' : 'Экскурсия добавлена в избранное.');
        if (accountSection && removing) {
            (accountList.querySelector('button') ?? status)?.focus();
        }
    } catch (error) {
        if (token === activeToken) feedback.textContent = error.message;
    } finally {
        pending.delete(tour.id);
        button.removeAttribute('aria-disabled');
    }
}

export function createFavoriteButton(tour, feedback) {
    const button = document.createElement('button');
    const icon = document.createElement('span');
    icon.setAttribute('aria-hidden', 'true');
    button.type = 'button';
    button.className = 'favorite-star';
    button.setAttribute('aria-label', 'Избранное: ' + tour.title);
    button.append(icon);
    button.addEventListener('click', () => toggleFavorite(tour, button, feedback));
    buttons.set(tour.id, button);
    setButton(button, favorites.has(tour.id));
    return button;
}

function favoriteRow(tour) {
    const row = document.createElement('li');
    const name = document.createElement(tour.status === 'published' ? 'a' : 'span');
    if (name.tagName === 'A') name.href = excursionLink(tour.id);
    name.textContent = tour.title + ' · ' + formatPrice(tour.price);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'favorite-star';
    remove.setAttribute('aria-label', 'Убрать из избранного: ' + tour.title);
    const icon = document.createElement('span');
    icon.textContent = '★';
    icon.setAttribute('aria-hidden', 'true');
    remove.append(icon);
    remove.addEventListener('click', () => toggleFavorite(tour, remove));
    row.append(name, remove);
    return row;
}

function syncAccount({ status: state, account }) {
    const token = state === 'signed-in' && account.role === 'user' ? sessionStorage.getItem('access_token') : null;
    if (token === activeToken) {
        if (token && !loaded && !load) loadFavorites();
        return;
    }
    load?.controller.abort();
    load = null;
    activeToken = token;
    loaded = false;
    favorites = new Map();
    renderFavorites(token && accountSection ? 'Загружаем избранное…' : '');
    if (token) loadFavorites();
}

if (status) {
    document.addEventListener('account-state', event => syncAccount(event.detail));
    window.addEventListener('pageshow', event => {
        if (event.persisted && activeToken && !pending.size) loadFavorites();
    });
    syncAccount(getAccountState());
}
