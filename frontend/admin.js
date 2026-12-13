import { adminRequest } from './admin-api.js';
import { loadPlaces } from './admin-content.js';
import { loadGuides } from './admin-guides.js';
import { loadExcursions } from './admin-excursions.js';
import { actionButton, actionGroup, appendRow, detailCell, openDialog, setStatus } from './admin-ui.js';

const dateFormat = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' });
const priceFormat = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB' });
const bookingStatuses = {
    pending: 'Ожидает подтверждения', confirmed: 'Подтверждено',
    cancelled: 'Отменено', completed: 'Завершено',
};
const paymentStatuses = { unpaid: 'Не оплачено', paid: 'Оплачено', refunded: 'Возвращено' };
const orderTypes = { quick: 'Быстрый заказ', cart: 'Из корзины' };

const sections = {
    users: {
        title: 'Пользователи',
        columns: ['Пользователь', 'Статус', 'Регистрация', 'Действия'],
        filters: [{ name: 'q', label: 'Имя или email', type: 'search', maxLength: 254 }],
        row(user) {
            const state = user.deleted_at ? 'Удалён' : user.is_active ? 'Активен' : 'Заблокирован';
            const actions = [];
            if (user.is_active && !user.deleted_at && !user.is_admin) {
                actions.push(actionButton('Назначить администратором', () => confirmPromotion(user)));
            }
            if (!user.deleted_at && user.id !== account.id) {
                actions.push(actionButton(user.is_active ? 'Заблокировать' : 'Разблокировать', () => changeUserStatus(user), user.is_active));
            }
            if (!user.is_admin) {
                const remove = actionButton('Удалить', () => confirmUserDeletion(user), true);
                remove.setAttribute('aria-label', 'Удалить пользователя ' + user.full_name);
                actions.push(remove);
            }
            return [
                detailCell(user.full_name, user.email),
                detailCell('', state + (user.is_admin ? ' · Администратор' : ''), 'status-label'),
                formatDate(user.created_at),
                actions.length ? actionGroup(...actions) : '—',
            ];
        },
    },
    organizations: {
        title: 'Организации',
        columns: ['Организация', 'Телефон', 'Статус', 'Регистрация', 'Действия'],
        filters: [{ name: 'q', label: 'Название или email', type: 'search', maxLength: 254 }],
        row(organization) {
            const state = organization.deleted_at ? 'Удалена' : organization.is_active ? 'Активна' : 'Заблокирована';
            return [
                detailCell(organization.name, organization.email),
                organization.phone,
                detailCell('', state, 'status-label'),
                formatDate(organization.created_at),
                organization.deleted_at ? '—' : actionButton(
                    organization.is_active ? 'Заблокировать' : 'Разблокировать',
                    () => confirmOrganizationStatus(organization),
                    organization.is_active,
                ),
            ];
        },
    },
    reviews: {
        title: 'Отзывы',
        columns: ['Отзыв', 'Экскурсия', 'Оценка', 'Статус', 'Действия'],
        filters: [
            { name: 'excursion_id', label: 'ID экскурсии', type: 'number' },
            { name: 'rating', label: 'Оценка', options: { 1: '1', 2: '2', 3: '3', 4: '4', 5: '5' } },
        ],
        row(review) {
            return [
                detailCell(review.user?.full_name, review.comment),
                detailCell(review.excursion?.title, formatDate(review.created_at)),
                review.rating + ' / 5',
                detailCell(review.is_hidden ? 'Скрыт' : 'Виден', review.hidden_reason),
                actionButton(review.is_hidden ? 'Восстановить' : 'Скрыть', () => moderateReview(review)),
            ];
        },
    },
    bookings: {
        title: 'Бронирования',
        columns: ['Заказ', 'Пользователь', 'Экскурсия и дата', 'Билеты и сумма', 'Статус'],
        filters: [
            { name: 'status_filter', label: 'Статус', options: bookingStatuses },
            { name: 'order_type', label: 'Тип заказа', options: orderTypes },
        ],
        row(booking) {
            return [
                detailCell('№ ' + booking.id, orderTypes[booking.order_type] || booking.order_type),
                detailCell(booking.user?.full_name, booking.user?.email),
                detailCell(booking.excursion?.title, formatDate(booking.session?.starts_at)),
                detailCell(priceFormat.format(Number(booking.total_price)), 'Билетов: ' + booking.seats),
                detailCell(bookingStatuses[booking.status] || booking.status, paymentStatuses[booking.payment_status]),
            ];
        },
    },
};

const nav = document.querySelector('#admin-nav');
const access = document.querySelector('#admin-access');
const accessStatus = document.querySelector('#access-status');
const login = document.querySelector('#admin-login');
const workspace = document.querySelector('#admin-workspace');
const records = document.querySelector('#records');
const recordsTitle = document.querySelector('#records-title');
const createAdmin = document.querySelector('#create-admin');
const totals = document.querySelector('#records-total');
const filterForm = document.querySelector('#record-filters');
const filterFields = document.querySelector('#filter-fields');
const region = document.querySelector('#results-region');
const rows = document.querySelector('#record-rows');
const head = document.querySelector('#record-head');
const status = document.querySelector('#records-status');
const pagination = document.querySelector('#record-pagination');
const previous = document.querySelector('#previous-page');
const next = document.querySelector('#next-page');
const content = document.querySelector('#content');

let account;
let section = '';
let page = 1;
let request;
let filters = new URLSearchParams();

function formatDate(value) {
    return value ? dateFormat.format(new Date(value)) : '';
}

function createFilter({ name, label, type, options, maxLength }) {
    const wrapper = document.createElement('label');
    let field;
    if (options) {
        field = document.createElement('select');
        field.append(new Option('Все', ''));
        for (const [value, text] of Object.entries(options)) field.append(new Option(text, value));
    } else {
        field = document.createElement('input');
        field.type = type;
        if (type === 'number') {
            field.min = '1';
            field.max = String(Number.MAX_SAFE_INTEGER);
            field.step = '1';
        }
        if (maxLength) field.maxLength = maxLength;
    }
    field.name = name;
    wrapper.append(label, field);
    return wrapper;
}

async function loadRecords(message = '') {
    request?.abort();
    const current = new AbortController();
    const config = sections[section];
    request = current;
    setStatus(status, 'Загружаем данные…');
    region.setAttribute('aria-busy', 'true');
    try {
        const params = new URLSearchParams(filters);
        params.set('page', page);
        const result = await adminRequest(section + '?' + params, { signal: current.signal });
        if (current.signal.aborted) return;
        if (!result.items.length && page > Math.max(1, result.pages)) {
            page = Math.max(1, result.pages);
            await loadRecords(message);
            return;
        }

        rows.replaceChildren();
        for (const item of result.items) appendRow(rows, config.row(item));
        totals.textContent = 'Всего: ' + result.total;
        totals.hidden = false;
        region.hidden = !result.items.length;
        pagination.hidden = result.pages <= 1;
        previous.disabled = page <= 1;
        next.disabled = page >= result.pages;
        document.querySelector('#page-number').textContent = 'Страница ' + page + ' из ' + result.pages;
        setStatus(status, message || (result.items.length ? '' : 'Записей не найдено.'));
    } catch (error) {
        if (current.signal.aborted) return;
        rows.replaceChildren();
        region.hidden = true;
        totals.hidden = true;
        pagination.hidden = true;
        setStatus(status, error.message, true);
    } finally {
        if (request === current) region.removeAttribute('aria-busy');
    }
}

createAdmin.addEventListener('click', () => {
    const fields = document.querySelector('#admin-fields').content.cloneNode(true);
    const toggle = fields.querySelector('button');
    const passwords = fields.querySelectorAll('input[type="password"]');
    toggle.addEventListener('click', () => {
        const show = toggle.getAttribute('aria-pressed') === 'false';
        toggle.setAttribute('aria-pressed', String(show));
        for (const input of passwords) input.type = show ? 'text' : 'password';
    });
    openDialog({
        title: 'Новый администратор',
        label: 'Создать администратора',
        content: fields,
        async action(data) {
            if (data.get('password') !== data.get('password_confirm')) {
                throw new Error('Пароли не совпадают.');
            }
            await adminRequest('users/administrators', { method: 'POST', body: Object.fromEntries(data) });
        },
        async onSuccess() {
            if (section !== 'users') return;
            filterForm.reset();
            filters = new URLSearchParams();
            page = 1;
            await loadRecords('Администратор создан.');
        },
    });
});

function confirmPromotion(user) {
    openDialog({
        title: 'Назначить администратором?',
        label: 'Назначить',
        content: user.full_name + ' (' + user.email + ') получит полный доступ к панели администратора.',
        async action() {
            await adminRequest('users/' + user.id + '/promote', { method: 'PATCH' });
        },
        async onSuccess() {
            if (section !== 'users') return;
            recordsTitle.focus();
            await loadRecords('Пользователь назначен администратором.');
        },
    });
}

function confirmOrganizationStatus(organization) {
    const blocking = organization.is_active;
    const verb = blocking ? 'Заблокировать' : 'Разблокировать';
    const consequence = blocking
        ? 'Организация потеряет доступ к кабинету. Её экскурсии и гиды будут скрыты, а новое бронирование станет недоступно.'
        : 'Доступ к кабинету и видимость опубликованных экскурсий восстановятся. Отдельно заблокированные экскурсии останутся скрыты.';
    openDialog({
        title: verb + ' организацию?',
        label: verb,
        content: '«' + organization.name + '». ' + consequence,
        danger: blocking,
        async action() {
            await adminRequest('organizations/' + organization.id + (blocking ? '/block' : '/unblock'), { method: 'PATCH' });
        },
        async onSuccess() {
            if (section !== 'organizations') return;
            recordsTitle.focus();
            await loadRecords(blocking ? 'Организация заблокирована.' : 'Организация разблокирована.');
        },
    });
}

function changeUserStatus(user) {
    const verb = user.is_active ? 'Заблокировать' : 'Разблокировать';
    openDialog({
        title: verb + ' пользователя?',
        label: verb,
        content: user.full_name + ' · ' + user.email,
        async action() {
            await adminRequest('users/' + user.id + (user.is_active ? '/block' : '/unblock'), { method: 'PATCH' });
            await loadRecords('Статус пользователя обновлён.');
        },
    });
}

function confirmUserDeletion(user) {
    const identity = document.createElement('p');
    identity.textContent = user.full_name + ' · ' + user.email;
    const consequence = document.createElement('p');
    consequence.textContent = 'Аккаунт будет удалён из базы без возможности восстановления.';
    const content = document.createDocumentFragment();
    content.append(identity, consequence);
    openDialog({
        title: 'Удалить пользователя?',
        label: 'Удалить из базы',
        content,
        danger: true,
        async action() {
            await adminRequest('users/' + user.id, { method: 'DELETE' });
        },
        async onSuccess() {
            if (section !== 'users') return;
            recordsTitle.focus();
            await loadRecords('Пользователь удалён из базы.');
        },
    });
}

function moderateReview(review) {
    openDialog({
        title: review.is_hidden ? 'Восстановить отзыв?' : 'Скрыть отзыв?',
        label: review.is_hidden ? 'Восстановить' : 'Скрыть',
        content: review.is_hidden
            ? 'Отзыв снова будет виден на сайте.'
            : document.querySelector('#reason-field').content.cloneNode(true),
        async action(data) {
            const reason = data.get('reason')?.trim();
            if (!review.is_hidden && (!reason || reason.length < 3)) {
                throw new Error('Введи причину скрытия, минимум 3 символа.');
            }
            await adminRequest('reviews/' + review.id + (review.is_hidden ? '/restore' : '/hide'), {
                method: 'PATCH',
                body: review.is_hidden ? undefined : { reason },
            });
            await loadRecords(review.is_hidden ? 'Отзыв восстановлен.' : 'Отзыв скрыт.');
        },
    });
}

function showSection() {
    const hash = location.hash.slice(1);
    const selected = hash === 'content' || Object.hasOwn(sections, hash) ? hash : 'users';
    if (selected === section) return;
    section = selected;
    request?.abort();
    for (const link of nav.querySelectorAll('a')) {
        if (link.hash === '#' + section) link.setAttribute('aria-current', 'page');
        else link.removeAttribute('aria-current');
    }
    const config = sections[section];
    records.hidden = !config;
    createAdmin.hidden = section !== 'users';
    content.hidden = !!config;
    if (!config) {
        loadPlaces();
        loadGuides();
        loadExcursions();
        return;
    }

    page = 1;
    filters = new URLSearchParams();
    recordsTitle.textContent = config.title;
    filterFields.replaceChildren(...config.filters.map(createFilter));
    head.replaceChildren(...config.columns.map(label => {
        const column = document.createElement('th');
        column.scope = 'col';
        column.textContent = label;
        return column;
    }));
    rows.replaceChildren();
    totals.hidden = true;
    region.hidden = true;
    pagination.hidden = true;
    loadRecords();
}

filterForm.addEventListener('submit', event => {
    event.preventDefault();
    filters = new URLSearchParams();
    for (const [name, value] of new FormData(filterForm)) {
        if (value.trim()) filters.set(name, value.trim());
    }
    page = 1;
    loadRecords();
});
previous.addEventListener('click', () => { page -= 1; loadRecords(); });
next.addEventListener('click', () => { page += 1; loadRecords(); });
window.addEventListener('hashchange', () => { if (account?.is_admin) showSection(); });

async function checkAccess() {
    const token = sessionStorage.getItem('access_token');
    try {
        if (token) {
            account = await getCurrentAccount(token);
            if (account.role === 'user' && account.is_admin) {
                access.hidden = true;
                nav.hidden = false;
                workspace.hidden = false;
                showSection();
                return;
            }
            setStatus(accessStatus, 'У этого аккаунта нет прав администратора.', true);
        } else {
            setStatus(accessStatus, 'Войди с учётной записью администратора.');
        }
    } catch (error) {
        setStatus(accessStatus, error.status === 401 ? 'Сессия истекла. Войди снова.' : 'Не удалось проверить доступ.', true);
    }
    login.hidden = false;
}

login.addEventListener('submit', async event => {
    event.preventDefault();
    const button = login.querySelector('button');
    button.disabled = true;
    setStatus(accessStatus, 'Выполняем вход…');
    try {
        const { access_token } = await loginUser(login.elements.identifier.value.trim(), login.elements.password.value);
        sessionStorage.setItem('access_token', access_token);
        login.reset();
        await checkAccess();
    } catch (error) {
        setStatus(accessStatus, error.message, true);
    } finally {
        button.disabled = false;
    }
});

checkAccess();
