import { adminRequest } from './admin-api.js';
import { actionButton, appendRow, openDialog, setStatus } from './admin-ui.js';

const excursionSelect = document.querySelector('#session-excursion');
const add = document.querySelector('#add-session');
const region = document.querySelector('#sessions-region');
const rows = document.querySelector('#session-rows');
const status = document.querySelector('#sessions-status');
const template = document.querySelector('#session-fields');
const dialog = document.querySelector('#admin-dialog');
const excursions = new Map();
const timeZone = 'Europe/Moscow';
const displayDate = new Intl.DateTimeFormat('ru-RU', { timeZone, dateStyle: 'medium', timeStyle: 'short' });
const fieldDate = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
const statusText = { open: 'Открыт', closed: 'Закрыт', cancelled: 'Отменён' };
let sessionRequest;

function inputDate(value) {
    if (globalThis.Temporal) {
        return Temporal.Instant.from(value).toZonedDateTimeISO(timeZone)
            .toPlainDateTime().toString({ smallestUnit: 'second' });
    }
    const parts = Object.fromEntries(fieldDate.formatToParts(new Date(value)).map(({ type, value }) => [type, value]));
    return parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute + ':' + parts.second;
}

async function loadSessions(message = '') {
    sessionRequest?.abort();
    const request = new AbortController();
    sessionRequest = request;
    const excursion = excursions.get(excursionSelect.value);
    add.disabled = !excursion;
    region.hidden = true;
    rows.replaceChildren();
    if (!excursion) {
        setStatus(status, 'Экскурсий пока нет.');
        return;
    }
    setStatus(status, 'Загружаем сеансы…');
    try {
        const sessions = await adminRequest('sessions?excursion_id=' + excursion.id, { signal: request.signal });
        if (request.signal.aborted) return;
        for (const session of sessions) {
            appendRow(rows, [
                displayDate.format(new Date(session.starts_at)),
                'Свободно ' + session.seats_left + ' из ' + session.seats_total,
                statusText[session.status] ?? session.status,
                actionButton('Редактировать', () => editSession(excursion, session)),
            ]);
        }
        region.hidden = !sessions.length;
        setStatus(status, message || (sessions.length ? '' : 'Сеансов пока нет.'));
    } catch (error) {
        if (!request.signal.aborted) setStatus(status, error.message, true);
    }
}

export async function loadSessionEditor() {
    const selected = excursionSelect.value;
    add.disabled = excursionSelect.disabled = true;
    setStatus(status, 'Загружаем экскурсии…');
    try {
        const options = await adminRequest('content/excursions');
        excursions.clear();
        for (const excursion of options) excursions.set(String(excursion.id), excursion);
        excursionSelect.replaceChildren(...options.map(excursion => new Option(excursion.title, excursion.id)));
        if (excursions.has(selected)) excursionSelect.value = selected;
        excursionSelect.disabled = !options.length;
        await loadSessions();
    } catch (error) {
        setStatus(status, error.message, true);
    }
}

function editSession(excursion, session) {
    const fields = template.content.cloneNode(true);
    const start = fields.querySelector('[name="starts_at"]');
    const capacity = fields.querySelector('[name="seats_total"]');
    capacity.max = Math.max(excursion.max_participants, session?.seats_total ?? 0);
    if (session) {
        start.value = inputDate(session.starts_at);
        capacity.value = session.seats_total;
    } else {
        capacity.value = excursion.max_participants;
    }
    const originalStart = start.value;
    openDialog({
        title: (session ? 'Редактировать сеанс' : 'Добавить сеанс') + ' · ' + excursion.title,
        label: 'Сохранить',
        content: fields,
        async action(data) {
            const body = {};
            const seats = Number(data.get('seats_total'));
            if (data.get('starts_at') !== originalStart) body.starts_at = data.get('starts_at');
            if (seats !== session?.seats_total) body.seats_total = seats;
            if (!session) body.excursion_id = excursion.id;
            await adminRequest(session ? 'sessions/' + session.id : 'sessions', {
                method: session ? 'PATCH' : 'POST',
                body,
            });
            await loadSessions('Сеанс сохранён.');
            dialog.addEventListener('close', () => add.focus(), { once: true });
        },
    });
}

excursionSelect.addEventListener('change', () => loadSessions());
add.addEventListener('click', () => editSession(excursions.get(excursionSelect.value)));
