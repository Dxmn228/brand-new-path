import { adminRequest } from './admin-api.js';
import { actionButton, actionGroup, appendRow, openDialog, setStatus } from './admin-ui.js';
import { showExcursionSessions } from './admin-sessions.js';
import { assetUrl } from './catalog-data.js';
import { showRoute, changedCoordinates, addedRoutePlaces, removedRoutePlaces } from './admin-route.js';
import { loadPlaces } from './admin-content.js';

const region = document.querySelector('#admin-excursions-region');
const rows = document.querySelector('#admin-excursions-rows');
const listStatus = document.querySelector('#admin-excursions-status');
const search = document.querySelector('#admin-excursion-search');
const workspace = document.querySelector('#excursion-workspace');
const heading = document.querySelector('#selected-excursion-title');
const sessionsHeading = document.querySelector('#sessions-title');
const form = document.querySelector('#edit-excursion-form');
const status = document.querySelector('#excursion-editor-status');
const submit = form.querySelector('button[type="submit"]');
const cover = form.elements.cover_photo_id;
const preview = document.querySelector('#excursion-cover-preview');
const themeOptions = document.querySelector('#theme-options');
const themeGroup = themeOptions.closest('fieldset');
const themeEditStatus = document.querySelector('#theme-edit-status');
const themeStatus = document.querySelector('#theme-status');
const addTheme = document.querySelector('#add-theme');
const numericFields = new Set(['duration_minutes', 'guide_id']);
const statusLabels = { draft: 'На рассмотрении', published: 'Опубликована', unpublished: 'Снята с публикации', rejected: 'Отклонена' };
const decision = form.elements.status;
const publicationNotice = document.querySelector('#excursion-organization-publication');
const blocked = form.elements.is_blocked;
const reason = form.elements.rejection_reason;
const reasonError = document.querySelector('#reason-error');
const reasonFields = document.querySelector('#rejection-fields');
const reasonLabel = document.querySelector('#excursion-reason-label');
let savedReason = '';

function updateReasonValidity() {
    reason.setCustomValidity(reason.required && !reason.value.trim() ? reasonError.textContent : '');
    const invalid = !reason.disabled && reason.matches(':user-invalid');
    reasonError.hidden = !invalid;
    reason.setAttribute('aria-invalid', String(invalid));
    if (invalid) reason.setAttribute('aria-describedby', reasonError.id);
    else reason.removeAttribute('aria-describedby');
}

function updateDecision() {
    const rejected = decision.value === 'rejected';
    const unpublished = decision.value === 'unpublished' && (!decision.disabled || selected?.status === 'unpublished');
    reasonFields.hidden = reason.disabled = !rejected && !unpublished;
    reason.required = rejected || (unpublished && (selected?.status !== 'unpublished' || Boolean(savedReason)));
    if (!reason.disabled) {
        reasonLabel.textContent = (rejected ? 'Причина отклонения' : 'Причина снятия с публикации')
            + ' для организации' + (reason.required ? ' (обязательно)' : ' (необязательно)');
        reasonError.textContent = rejected
            ? 'Объясните, почему заявка отклонена.'
            : 'Объясните, почему экскурсия снята с публикации.';
    }
    updateReasonValidity();
}

decision.addEventListener('change', () => {
    reason.value = decision.value === selected?.status ? savedReason : '';
    updateDecision();
});
for (const event of ['input', 'blur', 'invalid']) reason.addEventListener(event, updateReasonValidity);
let excursions = [];
let selected;
let listRequest;
let detailRequest;
let original;
let photos;

function effectiveStatus(status, organizationActive) {
    return status === 'published' && !organizationActive ? 'unpublished' : status;
}

function appendTheme(theme, checked) {
    const input = document.createElement('input');
    input.type = 'checkbox';
    input.name = 'theme_ids';
    input.value = theme.id;
    input.id = 'theme-' + theme.id;
    input.checked = checked;
    const label = document.createElement('label');
    label.htmlFor = input.id;
    const name = document.createElement('span');
    const rename = actionButton('Переименовать', () => {
        const fields = document.querySelector('#theme-fields').content.cloneNode(true);
        fields.querySelector('input').value = name.textContent;
        fields.querySelector('#theme-hint').textContent =
            'Новое название сразу появится у всех экскурсий с этой тематикой и в фильтре каталога.';
        openDialog({
            title: 'Переименовать тематику',
            label: 'Сохранить название',
            content: fields,
            async action(data) {
                const saved = await adminRequest('content/themes/' + theme.id, {
                    method: 'PATCH', body: { name: data.get('name').trim() },
                });
                updateName(saved.name);
            },
            onSuccess: () => setStatus(themeEditStatus, 'Название «' + name.textContent + '» сохранено.'),
        });
    });
    function updateName(value) {
        name.textContent = value;
        rename.setAttribute('aria-label', 'Переименовать тематику «' + value + '»');
    }
    rename.setAttribute('aria-haspopup', 'dialog');
    updateName(theme.name);
    label.append(input, name);
    const row = document.createElement('div');
    row.append(label, rename);
    themeOptions.append(row);
}

function createTheme(selectForExcursion) {
    openDialog({
        title: 'Новая тематика',
        label: 'Добавить тематику',
        content: document.querySelector('#theme-fields').content.cloneNode(true),
        action: async data => {
            const theme = await adminRequest('content/themes', {
                method: 'POST', body: { name: data.get('name').trim() },
            });
            if (!form.hidden) appendTheme(theme, selectForExcursion);
            if (selectForExcursion) {
                setStatus(status, 'Тематика создана и выбрана. Сохраните экскурсию, чтобы закрепить выбор.');
            } else {
                setStatus(themeStatus, 'Тематика «' + theme.name + '» добавлена. Её можно выбрать при редактировании экскурсии.');
            }
        },
    });
}

addTheme.addEventListener('click', () => createTheme(false));
document.querySelector('#add-excursion-theme').addEventListener('click', () => createTheme(true));

let previewUrl;
let previewRequest;

async function showCover() {
    previewRequest?.abort();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    preview.hidden = true;
    preview.removeAttribute('src');
    const source = assetUrl(photos.get(cover.value));
    if (!source) return;
    if (source === location.origin + '/site-media/excursion-photos/' + cover.value) {
        const request = new AbortController();
        previewRequest = request;
        try {
            const blob = await adminRequest('content/excursion-photos/' + cover.value, { signal: request.signal });
            if (request.signal.aborted) return;
            previewUrl = URL.createObjectURL(blob);
            preview.src = previewUrl;
        } catch {
            return;
        }
    } else {
        preview.src = source;
    }
    preview.hidden = false;
}

async function loadDetails(excursionId, focusThemes, message = '') {
    detailRequest?.abort();
    const request = new AbortController();
    detailRequest = request;
    form.hidden = true;
    addTheme.disabled = true;
    setStatus(status, 'Загружаем экскурсию…');
    try {
        const { excursion, guides, themes, places, available_places, organization_is_active } = await adminRequest(
            'content/excursions/' + excursionId, { signal: request.signal },
        );
        if (request.signal.aborted) return;
        form.elements.guide_id.replaceChildren(...guides.map(guide =>
            new Option(guide.full_name + (guide.is_published && organization_is_active ? '' : ' (снят с публикации)'), guide.id)
        ));
        photos = new Map(excursion.photos.map(photo => [String(photo.id), photo.url]));
        const currentCover = excursion.photos.find(photo => photo.is_cover);
        const photoOptions = excursion.photos.map((photo, index) => new Option('Фото ' + (index + 1), photo.id));
        cover.replaceChildren(new Option(photos.size ? 'Без обложки' : 'Фотографий пока нет', ''), ...photoOptions);
        cover.disabled = !photos.size;

        themeOptions.replaceChildren();
        setStatus(themeEditStatus, '');
        form.reset();
        for (const field of form.querySelectorAll('[name]:not([name^="point_"]):not([name="is_blocked"])')) {
            field.value = field === cover ? currentCover?.id ?? '' : excursion[field.name] ?? '';
        }
        blocked.checked = excursion.is_blocked;
        decision.value = effectiveStatus(excursion.status, organization_is_active);
        savedReason = excursion.rejection_reason ?? '';
        decision.disabled = !organization_is_active;
        publicationNotice.hidden = organization_is_active;
        const assigned = new Set(excursion.themes.map(theme => theme.id));
        for (const theme of themes) appendTheme(theme, assigned.has(theme.id));
        updateDecision();
        showRoute(excursion, places, available_places);
        original = new FormData(form);
        showCover();
        form.hidden = false;
        if (focusThemes) themeGroup.focus();
        setStatus(status, message);
    } catch (error) {
        if (!request.signal.aborted) setStatus(status, error.message, true);
    } finally {
        if (request === detailRequest) addTheme.disabled = false;
    }
}

function openExcursion(excursion, focusTarget) {
    if (submit.disabled) return;
    if (selected !== excursion || (focusTarget === themeGroup && form.hidden)) {
        selected = excursion;
        workspace.hidden = false;
        heading.textContent = excursion.title;
        loadDetails(excursion.id, focusTarget === themeGroup);
        showExcursionSessions(excursion);
        renderExcursions();
    }
    focusTarget?.focus();
}

function renderExcursions() {
    rows.replaceChildren();
    const term = search.value.trim().toLocaleLowerCase('ru-RU');
    const filtered = excursions.filter(item => item.title.toLocaleLowerCase('ru-RU').includes(term));
    for (const excursion of filtered) {
        const edit = actionButton('Редактировать', () => openExcursion(excursion, heading));
        const themes = actionButton('Тематики', () => openExcursion(excursion, themeGroup));
        themes.setAttribute('aria-label', 'Тематики экскурсии «' + excursion.title + '»');
        const sessions = actionButton('Сеансы', () => openExcursion(excursion, sessionsHeading));
        const remove = actionButton('Удалить', () => confirmExcursionDeletion(excursion), true);
        edit.setAttribute('aria-label', 'Редактировать экскурсию «' + excursion.title + '»');
        sessions.setAttribute('aria-label', 'Сеансы экскурсии «' + excursion.title + '»');
        remove.setAttribute('aria-label', 'Удалить экскурсию «' + excursion.title + '»');
        appendRow(rows, [
            excursion.title,
            excursion.organization_name,
            statusLabels[effectiveStatus(excursion.status, excursion.organization_is_active)]
                + (excursion.is_blocked ? ' · Заблокирована' : '')
                + (!excursion.organization_is_active ? ' · Организация заблокирована' : ''),
            actionGroup(edit, themes, sessions, remove),
        ]);
        if (excursion === selected) rows.lastElementChild.setAttribute('aria-current', 'true');
    }
    region.hidden = !filtered.length;
    setStatus(listStatus, filtered.length ? '' : term ? 'Экскурсии не найдены.' : 'Экскурсий пока нет.');
}
search.addEventListener('input', renderExcursions);

function confirmExcursionDeletion(excursion) {
    if (submit.disabled) return;
    openDialog({
        title: 'Удалить экскурсию?',
        label: 'Удалить экскурсию',
        content: 'Экскурсия «' + excursion.title + '» будет удалена вместе с её сеансами. Восстановить её будет невозможно.',
        danger: true,
        action: () => adminRequest('content/excursions/' + excursion.id, { method: 'DELETE' }),
        async onSuccess() {
            if (selected?.id === excursion.id) selected = undefined;
            await Promise.all([loadExcursions('Экскурсия удалена.'), loadPlaces()]);
            search.focus();
        },
    });
}

export async function loadExcursions(success = '') {
    if (submit.disabled) return;
    listRequest?.abort();
    detailRequest?.abort();
    const request = new AbortController();
    listRequest = request;
    region.hidden = workspace.hidden = true;
    showExcursionSessions(null);
    setStatus(listStatus, 'Загружаем экскурсии…');
    try {
        const records = await adminRequest('content/excursions', { signal: request.signal });
        if (request.signal.aborted) return;
        excursions = records;
        const previous = excursions.find(excursion => excursion.id === selected?.id);
        if (previous) openExcursion(previous);
        else renderExcursions();
        if (success) setStatus(listStatus, success);
    } catch (error) {
        if (!request.signal.aborted) setStatus(listStatus, error.message, true);
    }
}

cover.addEventListener('change', showCover);
preview.addEventListener('error', () => { preview.hidden = true; });

form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    const values = new FormData(form);
    const body = {};
    if (values.has('is_blocked') !== original.has('is_blocked')) body.is_blocked = blocked.checked;
    const addedPlaces = addedRoutePlaces();
    const removedPlaces = removedRoutePlaces();
    if (addedPlaces.length) body.add_place_ids = addedPlaces;
    if (removedPlaces.length) body.remove_place_ids = removedPlaces;
    const coordinates = changedCoordinates(values, original);
    if (coordinates.length) body.place_coordinates = coordinates;
    const themes = values.getAll('theme_ids');
    if (themes.join() !== original.getAll('theme_ids').join()) {
        body.theme_ids = themes.map(Number);
    }
    for (const [field, value] of values) {
        if (field.startsWith('point_') || field === 'is_blocked') continue;
        if (field === 'theme_ids' || value === original.get(field)) continue;
        if (field === 'cover_photo_id') {
            body.cover_photo_id = value === '' ? null : Number(value);
        } else {
            body[field] = numericFields.has(field) ? Number(value) : value.trim() || null;
        }
    }
    if (body.status && reason.required) body.rejection_reason = reason.value.trim();
    if (!Object.keys(body).length) {
        setStatus(status, 'Изменений нет.');
        return;
    }

    submit.disabled = true;
    setStatus(status, 'Сохраняем экскурсию…');
    try {
        await adminRequest('content/excursions/' + selected.id, { method: 'PATCH', body });
        original = values;
        if (coordinates.length || removedPlaces.length) loadPlaces();
        if (body.status && !['rejected', 'unpublished'].includes(body.status)) {
            savedReason = reason.value = '';
        } else if ('rejection_reason' in body) {
            savedReason = body.rejection_reason ?? '';
        }
        if (body.title) {
            selected.title = body.title;
            heading.textContent = body.title;
        }
        if (body.status) selected.status = body.status;
        updateDecision();
        if ('is_blocked' in body) selected.is_blocked = body.is_blocked;
        if (body.title || body.status || 'is_blocked' in body) renderExcursions();
        if (addedPlaces.length || removedPlaces.length) await loadDetails(selected.id, false, 'Экскурсия сохранена.');
        else setStatus(status, 'Экскурсия сохранена.');
    } catch (error) {
        setStatus(status, error.message, true);
    } finally {
        submit.disabled = false;
    }
});
