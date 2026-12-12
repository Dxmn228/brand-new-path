import { adminRequest } from './admin-api.js';
import { actionButton, appendRow, openDialog, setStatus } from './admin-ui.js';

const add = document.querySelector('#add-session');
const region = document.querySelector('#sessions-region');
const rows = document.querySelector('#session-rows');
const status = document.querySelector('#sessions-status');
const template = document.querySelector('#session-fields');
const dialog = document.querySelector('#admin-dialog');
const timeZone = 'Europe/Moscow';
const displayDate = new Intl.DateTimeFormat('ru-RU', { timeZone, dateStyle: 'medium', timeStyle: 'short' });
const fieldDate = new Intl.DateTimeFormat('en-GB', {
    timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
});
const statusText = { open: 'Открыт', closed: 'Закрыт', cancelled: 'Отменён' };
let sessionRequest;
let activeExcursion;
let sessionStatusTimer;

function inputDate(value) {
    if (globalThis.Temporal) {
        return Temporal.Instant.from(value).toZonedDateTimeISO(timeZone)
            .toPlainDateTime().toString({ smallestUnit: 'second' });
    }
    const parts = Object.fromEntries(fieldDate.formatToParts(new Date(value)).map(({ type, value }) => [type, value]));
    return parts.year + '-' + parts.month + '-' + parts.day + 'T' + parts.hour + ':' + parts.minute + ':' + parts.second;
}

function showSessionStatus(view, now) {
    const { session, startsAt, spots, label, edit } = view;
    const hasStarted = startsAt <= now;
    const closed = session.status === 'open' && hasStarted;
    edit.disabled = hasStarted;
    if (hasStarted) edit.textContent = 'Редактирование недоступно';
    const state = closed ? 'closed' : session.status;
    label.textContent = statusText[state] ?? state;
    spots.textContent = state === 'open'
        ? 'Свободно ' + session.seats_left + ' из ' + session.seats_total
        : 'Забронировано ' + (session.seats_total - session.seats_left) + ' из ' + session.seats_total;
    return startsAt > now ? startsAt : Infinity;
}

function refreshSessionStatuses(views) {
    const now = Date.now();
    let nextStart = Infinity;
    for (const view of views) nextStart = Math.min(nextStart, showSessionStatus(view, now));
    if (Number.isFinite(nextStart)) {
        sessionStatusTimer = setTimeout(
            () => refreshSessionStatuses(views), Math.min(nextStart - now, 2_147_483_647),
        );
    }
}

export async function showExcursionSessions(excursion, message = '') {
    activeExcursion = excursion;
    clearTimeout(sessionStatusTimer);
    sessionRequest?.abort();
    const request = new AbortController();
    sessionRequest = request;
    add.disabled = !excursion;
    region.hidden = true;
    rows.replaceChildren();
    if (!excursion) {
        setStatus(status, '');
        return;
    }
    setStatus(status, 'Загружаем сеансы…');
    try {
        const sessions = await adminRequest('sessions?excursion_id=' + excursion.id, { signal: request.signal });
        if (request.signal.aborted) return;
        const views = sessions.map(session => {
            const spots = document.createElement('span');
            const label = document.createElement('span');
            const edit = actionButton('Редактировать', () => editSession(excursion, session));
            appendRow(rows, [
                displayDate.format(new Date(session.starts_at)),
                spots,
                label,
                edit,
            ]);
            return { session, spots, label, edit, startsAt: Date.parse(session.starts_at) };
        });
        refreshSessionStatuses(views);
        region.hidden = !sessions.length;
        setStatus(status, message || (sessions.length ? '' : 'Сеансов пока нет.'));
    } catch (error) {
        if (!request.signal.aborted) setStatus(status, error.message, true);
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
            await showExcursionSessions(excursion, 'Сеанс сохранён.');
            dialog.addEventListener('close', () => add.focus(), { once: true });
        },
    });
}

add.addEventListener('click', () => editSession(activeExcursion));
