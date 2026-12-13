import { limitSessionStart } from './session-input.js';

const fieldsTemplate = document.querySelector('#organization-session-fields');
const sessionDate = new Intl.DateTimeFormat('ru-RU', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Moscow',
});

function node(tag, text = '') {
    const element = document.createElement(tag);
    element.textContent = text;
    return element;
}

function button(text, type = 'button') {
    const element = node('button', text);
    element.className = 'quick-buy';
    element.type = type;
    return element;
}

function sessionValues(container) {
    return {
        starts_at: container.querySelector('[name="starts_at"]').value,
        seats_total: container.querySelector('[name="seats_total"]').valueAsNumber,
    };
}

export function setupDraftSessions(form) {
    const list = document.querySelector('#proposed-sessions');
    const add = document.querySelector('#add-proposed-session');
    const maximum = form.elements.max_participants;

    function updateCapacity() {
        for (const input of list.querySelectorAll('[name="seats_total"]')) {
            input.max = maximum.value || '32767';
        }
    }
    maximum.addEventListener('input', updateCapacity);
    add.addEventListener('click', () => {
        const group = node('fieldset');
        const remove = button('Убрать сеанс');
        group.className = 'organization-session-fields';
        group.append(node('legend', 'Сеанс'), fieldsTemplate.content.cloneNode(true), remove);
        limitSessionStart(group.querySelector('[name="starts_at"]'));
        remove.addEventListener('click', () => {
            group.remove();
            add.disabled = false;
            add.focus();
        });
        list.append(group);
        updateCapacity();
        add.disabled = list.childElementCount >= 30;
        group.querySelector('input').focus();
    });
    form.addEventListener('reset', () => {
        list.replaceChildren();
        add.disabled = false;
    });
    return () => Array.from(list.children, sessionValues);
}

export function createSessionPanel(record, request, isCurrent, onUnpublished) {
    const panel = node('details');
    const editable = record.status === 'published' && !record.is_blocked;
    const status = node('p');
    status.setAttribute('role', 'status');
    const list = node('ul');
    list.className = 'organization-session-list';
    panel.append(node('summary', editable ? 'Сеансы и публикация' : 'Ближайшие сеансы'), list, status);
    const path = '/organizations/excursions/' + record.id;
    let requestVersion = 0;

    function showSessions(sessions) {
        list.replaceChildren(...sessions.map(session => node('li',
            sessionDate.format(new Date(session.starts_at)) + ' · Мест: ' + session.seats_total
            + (session.status === 'closed' ? ' · Закрыт' : session.status === 'cancelled' ? ' · Отменён' : '')
        )));
        if (!sessions.length) list.append(node('li', 'Будущих сеансов пока нет.'));
    }

    async function refreshSessions() {
        if (!isCurrent()) return;
        const version = ++requestVersion;
        status.textContent = 'Загружаем сеансы…';
        try {
            const sessions = await request(path + '/sessions');
            if (!isCurrent() || version !== requestVersion) return;
            showSessions(sessions);
            status.textContent = '';
        } catch (error) {
            if (isCurrent() && version === requestVersion) status.textContent = error.message;
        }
    }
    panel.addEventListener('toggle', () => { if (panel.open) refreshSessions(); });
    if (!editable) return panel;

    const form = node('form');
    const fields = node('fieldset');
    fields.className = 'organization-session-fields';
    fields.append(node('legend', 'Новый сеанс'), fieldsTemplate.content.cloneNode(true));
    limitSessionStart(fields.querySelector('[name="starts_at"]'));
    fields.querySelector('[name="seats_total"]').max = record.max_participants;
    const save = button('Добавить сеанс', 'submit');
    const unpublish = button('Снять с публикации');
    const feedback = node('p');
    feedback.setAttribute('role', 'status');
    fields.append(save);
    form.append(fields);
    panel.append(form, node('p', 'После снятия экскурсия пропадёт из каталога. Созданные сеансы и бронирования сохранятся.'), unpublish, feedback);

    async function change(message, action) {
        if (!isCurrent() || save.disabled) return;
        save.disabled = unpublish.disabled = true;
        feedback.textContent = message;
        try {
            await action();
        } catch (error) {
            if (isCurrent()) feedback.textContent = error.message;
        } finally {
            save.disabled = unpublish.disabled = false;
        }
    }
    form.addEventListener('submit', event => {
        event.preventDefault();
        change('Добавляем сеанс…', async () => {
            await request(path + '/sessions', { data: sessionValues(form) });
            if (!isCurrent()) return;
            form.reset();
            feedback.textContent = 'Сеанс добавлен.';
            await refreshSessions();
        });
    });
    unpublish.addEventListener('click', () => {
        change('Снимаем экскурсию с публикации…', async () => {
            const saved = await request(path + '/unpublish', { method: 'POST' });
            if (isCurrent()) onUnpublished(saved);
        });
    });
    return panel;
}
