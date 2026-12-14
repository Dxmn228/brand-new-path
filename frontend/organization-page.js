import { createSessionPanel, setupDraftSessions } from './organization-sessions.js';
import { closeExcursionEditor, excursionActions } from './organization-excursion-editor.js';

const registration = document.querySelector('#organization-registration');
const registerForm = document.querySelector('#organization-register-form');
const workspace = document.querySelector('#organization-workspace');
const guideForm = document.querySelector('#organization-guide-form');
const guideEditor = document.querySelector('#organization-guide-profile');
const profileForm = document.querySelector('#organization-guide-profile-form');
const profileGuide = profileForm.elements.guide_id;
const profileSave = profileForm.querySelector('button[type="submit"]');
const deleteGuide = document.querySelector('#organization-delete-guide');
const guideDeleteDialog = document.querySelector('#organization-guide-delete-dialog');
const guideDeleteForm = document.querySelector('#organization-delete-guide-form');
const guideDeleteStatus = guideDeleteDialog.querySelector('[role="status"]');
const guideDeleteCancel = guideDeleteDialog.querySelector('[method="dialog"] button');
let guideToDelete;
const guidesById = new Map();
const excursionForm = document.querySelector('#organization-excursion-form');
const draftSessions = setupDraftSessions(excursionForm);
const guideSelect = excursionForm.elements.guide_id;
const themeSelect = excursionForm.elements.theme_id;
const guideStatus = document.querySelector('#organization-guides-status');
const themeStatus = document.querySelector('#organization-themes-status');
const applicationStatus = document.querySelector('#organization-applications-status');
const applications = document.querySelector('#organization-applications');
const statusLabels = {
    draft: 'Заявка на рассмотрении',
    published: 'Заявка одобрена. Экскурсия опубликована в каталоге.',
    rejected: 'Заявка отклонена',
    unpublished: 'Снята с публикации',
};
let organizationSession;

function setStatus(element, message, error = false) {
    element.textContent = message;
    element.dataset.error = String(error);
}

async function request(path, { session, data, method = data ? 'POST' : 'GET' } = {}) {
    const headers = {};
    if (session) headers.Authorization = 'Bearer ' + session.token;
    const multipart = data instanceof FormData;
    if (data && !multipart) headers['Content-Type'] = 'application/json';
    const response = await fetch(path, {
        method,
        headers,
        body: multipart ? data : JSON.stringify(data),
        signal: session?.controller.signal,
        cache: 'no-store',
    });
    if (response.status === 204) return null;
    const result = await response.json().catch(() => null);
    if (response.ok && result !== null) return result;
    if (response.status === 401 && isCurrent(session)) {
        await checkAuthentication();
        throw new Error('Войдите в аккаунт организации ещё раз.');
    }
    if (response.status < 500 && typeof result?.detail === 'string') throw new Error(result.detail);
    if (response.status === 413) throw new Error('Загрузка слишком большая. Выберите меньше фотографий.');
    if (response.status === 422) throw new Error('Проверьте заполненные поля и попробуйте ещё раз.');
    throw new Error('Сервер не смог обработать запрос. Попробуйте ещё раз.');
}

function isCurrent(session) {
    return Boolean(session && organizationSession === session && sessionStorage.getItem('access_token') === session.token);
}

function canRegister() {
    return getAccountState().status === 'guest' && !sessionStorage.getItem('access_token');
}

function openRegistrationFromLink() {
    if (!registration.hidden && location.hash === '#organization-registration') {
        registration.open = true;
        registration.querySelector('summary').focus();
    }
}

function applicationRow(record, session) {
    const row = document.createElement('li');
    const title = document.createElement('strong');
    title.textContent = record.title;
    row.dataset.status = record.is_blocked ? 'blocked' : record.status;
    const decision = document.createElement('p');
    decision.textContent = record.is_blocked
        ? 'Экскурсия заблокирована администратором.'
        : statusLabels[record.status] ?? record.status;
    row.append(title, decision);
    if (['rejected', 'unpublished'].includes(record.status) && record.rejection_reason) {
        const explanation = document.createElement('p');
        const label = record.status === 'rejected' ? 'Причина отказа' : 'Причина снятия с публикации';
        explanation.textContent = label + ' — ' + record.rejection_reason;
        row.append(explanation);
    }
    if (!record.is_blocked && ['published', 'unpublished'].includes(record.status)) {
        row.append(excursionActions(record, {
            request: (path, options) => request(path, { ...options, session }),
            async onComplete(saved) {
                await session.applicationsReady;
                if (!isCurrent(session)) return;
                const currentRow = applications.querySelector('[data-excursion-id="' + record.id + '"]');
                if (saved) {
                    const replacement = applicationRow({ ...record, ...saved }, session);
                    currentRow?.replaceWith(replacement);
                    replacement.querySelector('.organization-excursion-actions button')?.focus();
                } else {
                    currentRow?.remove();
                    workspace.querySelector('h2').focus();
                }
                session.signature = null;
                setStatus(applicationStatus, saved
                    ? 'Изменения экскурсии сохранены.'
                    : 'Экскурсия «' + record.title + '» удалена.');
            },
        }));
    }
    row.dataset.excursionId = record.id;
    row.append(createSessionPanel(
        record,
        (path, options) => request(path, { ...options, session }),
        () => isCurrent(session),
        saved => {
            if (!row.isConnected) return;
            const replacement = applicationRow(saved, session);
            row.replaceWith(replacement);
            replacement.querySelector('summary').focus();
            setStatus(applicationStatus, 'Экскурсия «' + saved.title + '» снята с публикации.');
        },
    ));
    return row;
}

async function loadApplications(session, refresh = false) {
    if (!refresh) setStatus(applicationStatus, 'Загружаем заявки…');
    try {
        const records = await request('/organizations/excursions', { session });
        if (!isCurrent(session)) return;
        const signature = JSON.stringify(records.map(({id, title, status, rejection_reason, is_blocked, max_participants}) =>
            [id, title, status, rejection_reason, is_blocked, max_participants]));
        if (signature !== session.signature) {
            applications.replaceChildren();
            for (const record of records) applications.append(applicationRow(record, session));
            session.signature = signature;
        }
        setStatus(applicationStatus, records.length ? '' : 'Заявок пока нет.');
    } catch {
        if (isCurrent(session)) setStatus(applicationStatus, 'Не удалось обновить заявки. Повторим попытку автоматически.', true);
    } finally {
        if (isCurrent(session)) session.loading = false;
    }
}

function refreshApplications() {
    const session = organizationSession;
    if (document.hidden || !isCurrent(session) || session.loading || session.submitting) return;
    session.loading = true;
    session.applicationsReady = loadApplications(session, true);
}

document.addEventListener('visibilitychange', refreshApplications);

async function loadGuides(session) {
    setStatus(guideStatus, 'Загружаем гидов…');
    try {
        const guides = await request('/organizations/guides', { session });
        if (!isCurrent(session)) return;
        for (const guide of guides) addGuideOption(guide);
        setStatus(guideStatus, guideSelect.options.length > 1 ? '' : 'Нужен опубликованный гид для заявки.');
        if (!guides.length) document.querySelector('#organization-guide').open = true;
    } catch {
        if (isCurrent(session)) setStatus(guideStatus, 'Не удалось загрузить список гидов. Обновите страницу для повторной попытки.', true);
    }
}

function addGuideOption(guide, selected = false) {
    guidesById.set(String(guide.id), guide);
    profileGuide.add(new Option(guide.full_name, guide.id));
    guideEditor.hidden = false;
    if (guide.is_published) guideSelect.add(new Option(guide.full_name, guide.id, false, selected));
}

function showGuideProfile(guideId) {
    profileForm.reset();
    profileGuide.value = guideId;
    const guide = guidesById.get(guideId);
    profileForm.elements.bio.value = guide?.bio ?? '';
    profileForm.elements.experience_years.value = guide?.experience_years ?? '';
    deleteGuide.disabled = !guide;
    setStatus(profileForm.querySelector('[role="status"]'), '');
}

profileGuide.addEventListener('change', () => showGuideProfile(profileGuide.value));

async function loadThemes(session) {
    try {
        const themes = await request('/themes', { session });
        if (isCurrent(session)) themeSelect.append(...themes.map(theme => new Option(theme.name, theme.id)));
    } catch {
        if (isCurrent(session)) setStatus(themeStatus, 'Список тематик временно недоступен. Поле можно пропустить.', true);
    }
}

function updateWorkspace({ status, account }) {
    const wasHidden = registration.hidden;
    registration.hidden = status !== 'guest';
    if (wasHidden) {
        openRegistrationFromLink();
    } else if (registration.hidden) {
        registerForm.reset();
        setStatus(registerForm.querySelector('[role="status"]'), '');
    }

    const token = status === 'signed-in' && account?.role === 'organization'
        ? sessionStorage.getItem('access_token')
        : null;
    if (token && organizationSession?.token === token) return;
    closeExcursionEditor();
    if (guideDeleteDialog.open) guideDeleteDialog.close();
    guideToDelete = null;
    deleteGuide.disabled = true;
    organizationSession?.controller.abort();
    organizationSession = null;
    workspace.hidden = !token;
    for (const form of [guideForm, profileForm, excursionForm]) {
        form.reset();
        setStatus(form.querySelector('[role="status"]'), '');
    }
    applications.replaceChildren();
    guideSelect.replaceChildren(new Option('Выберите гида', ''));
    profileGuide.replaceChildren(new Option('Выберите гида', ''));
    guidesById.clear();
    guideEditor.hidden = true;
    guideEditor.open = false;
    themeSelect.replaceChildren(new Option('Без тематики', ''));
    setStatus(themeStatus, '');
    if (!token) return;

    const session = { token, controller: new AbortController(), loading: true };
    organizationSession = session;
    const timer = setInterval(refreshApplications, 30000);
    session.controller.signal.addEventListener('abort', () => clearInterval(timer), { once: true });
    session.guidesReady = loadGuides(session);
    session.applicationsReady = loadApplications(session);
    loadThemes(session);
}

function setupPhotoPicker(picker) {
    const input = picker.querySelector('input');
    const previews = picker.querySelector('.photo-previews');
    const clear = picker.querySelector('button');
    function reset() {
        for (const image of previews.children) URL.revokeObjectURL(image.src);
        previews.replaceChildren();
        input.setCustomValidity('');
        clear.hidden = true;
    }
    input.addEventListener('change', () => {
        reset();
        const files = Array.from(input.files);
        clear.hidden = !files.length;
        if (files.length > 5) input.setCustomValidity('Выберите не больше пяти фотографий.');
        else if (files.some(file => file.size > 5 * 1024 * 1024)) input.setCustomValidity('Каждая фотография должна быть до 5 МБ.');
        else if (files.some(file => !['image/jpeg', 'image/png', 'image/webp'].includes(file.type))) {
            input.setCustomValidity('Выберите файлы JPEG, PNG или WebP.');
        }
        if (!input.reportValidity()) return;
        files.forEach((file, index) => {
            const image = document.createElement('img');
            image.alt = (input.multiple && !index ? 'Обложка — ' : '') + file.name;
            image.src = URL.createObjectURL(file);
            previews.append(image);
        });
    });
    clear.addEventListener('click', () => {
        input.value = '';
        reset();
        input.focus();
    });
    input.form.addEventListener('reset', reset);
}

document.querySelectorAll('.organization-panel .photo-picker').forEach(setupPhotoPicker);

function handleSubmit(form, pendingMessage, submit) {
    const button = form.querySelector('button[type="submit"]');
    const status = form.querySelector('[role="status"]');
    status.tabIndex = -1;
    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (button.disabled) return;
        const fields = Object.fromEntries(new FormData(form));
        const session = organizationSession;
        if (session && form === excursionForm) session.submitting = true;
        button.disabled = true;
        setStatus(status, pendingMessage);
        try {
            await submit(fields, status, session);
        } catch (error) {
            if (form === registerForm ? canRegister() : isCurrent(session)) {
                setStatus(status, error instanceof TypeError ? 'Не удалось связаться с сервером.' : error.message, true);
                status.focus();
            }
        } finally {
            if (session && form === excursionForm) session.submitting = false;
            button.disabled = false;
        }
    });
}

handleSubmit(registerForm, 'Создаём аккаунт…', async (fields, status) => {
    if (!canRegister()) return;
    fields.name = fields.name.trim();
    if (!fields.name) throw new Error('Укажите название организации.');
    if (!/\p{L}/u.test(fields.password) || !/\p{Nd}/u.test(fields.password)) {
        throw new Error('Добавьте в пароль хотя бы одну букву и одну цифру.');
    }
    if (fields.password !== fields.password_confirm) throw new Error('Пароли не совпадают.');
    fields.website = fields.website.trim() || null;
    const { access_token: token } = await request('/auth/register/organization', { data: fields });
    if (!canRegister()) return;
    registerForm.reset();
    setStatus(status, '');
    sessionStorage.setItem('access_token', token);
    document.dispatchEvent(new Event('account-login'));
    await checkAuthentication();
    if (isCurrent(organizationSession)) document.querySelector('#organization-workspace-title').focus();
});

handleSubmit(guideForm, 'Сохраняем гида…', async (fields, status, session) => {
    if (!isCurrent(session)) return;
    const fullName = fields.full_name.trim();
    if (!fullName) throw new Error('Укажите имя гида.');
    await session.guidesReady;
    if (!isCurrent(session)) return;
    const photo = fields.photo;
    const profile = { full_name: fullName };
    const bio = fields.bio.trim();
    if (bio) profile.bio = bio;
    if (fields.experience_years !== '') profile.experience_years = Number(fields.experience_years);
    let data = profile;
    if (photo.name) {
        data = new FormData();
        for (const [key, value] of Object.entries(profile)) data.append(key, value);
        data.append('photo', photo);
    }
    const guide = await request(photo.name ? guideForm.action : '/organizations/guides', { session, data });
    if (!isCurrent(session)) return;
    addGuideOption(guide, true);
    guideForm.reset();
    setStatus(guideStatus, '');
    setStatus(status, 'Гид добавлен и выбран для новой заявки.');
});

handleSubmit(profileForm, 'Сохраняем изменения…', async (fields, status, session) => {
    if (!isCurrent(session) || !guidesById.has(fields.guide_id)) return;
    const profile = {
        bio: fields.bio.trim() || null,
        experience_years: fields.experience_years === '' ? null : Number(fields.experience_years),
    };
    const photo = fields.photo;
    let path = '/organizations/guides/' + fields.guide_id;
    let data = profile;
    if (photo.name) {
        path += '/with-photo';
        data = new FormData();
        data.append('data', JSON.stringify(profile));
        data.append('photo', photo);
    }
    const updated = await request(path, { session, method: 'PATCH', data });
    if (!isCurrent(session)) return;
    guidesById.set(String(updated.id), updated);
    if (profileGuide.value === fields.guide_id) {
        showGuideProfile(fields.guide_id);
        setStatus(status, 'Профиль гида сохранён.');
    }
});

deleteGuide.addEventListener('click', () => {
    const guide = guidesById.get(profileGuide.value);
    if (!guide || profileSave.disabled || !isCurrent(organizationSession)) return;
    guideToDelete = { guide, session: organizationSession };
    document.querySelector('#organization-guide-delete-description').textContent =
        'Профиль гида «' + guide.full_name + '» будет удалён. Восстановить его будет невозможно.';
    setStatus(guideDeleteStatus, '');
    guideDeleteDialog.showModal();
});

guideDeleteDialog.addEventListener('cancel', event => {
    if (guideDeleteCancel.disabled) event.preventDefault();
});

guideDeleteForm.addEventListener('submit', async event => {
    event.preventDefault();
    if (!guideToDelete || guideDeleteCancel.disabled) return;
    const { guide, session } = guideToDelete;
    const confirm = guideDeleteForm.querySelector('button');
    confirm.disabled = guideDeleteCancel.disabled = true;
    setStatus(guideDeleteStatus, 'Удаляем гида…');
    try {
        await request('/organizations/guides/' + guide.id, { session, method: 'DELETE' });
        if (!isCurrent(session)) return;
        const id = String(guide.id);
        guidesById.delete(id);
        for (const select of [profileGuide, guideSelect]) {
            Array.from(select.options).find(option => option.value === id)?.remove();
        }
        guideDeleteDialog.close();
        showGuideProfile('');
        guideEditor.hidden = !guidesById.size;
        setStatus(guideStatus, 'Гид удалён.');
        if (guideEditor.hidden) document.querySelector('#organization-guide summary').focus();
        else profileGuide.focus();
    } catch (error) {
        if (isCurrent(session)) {
            setStatus(guideDeleteStatus, error.message, true);
            guideDeleteStatus.focus();
        }
    } finally {
        confirm.disabled = guideDeleteCancel.disabled = false;
    }
});

const proposedPlaces = document.querySelector('#proposed-places');
const addPlace = document.querySelector('#add-proposed-place');
let placeNumber = 0;
addPlace.addEventListener('click', () => {
    const row = document.createElement('fieldset');
    const legend = document.createElement('legend');
    legend.textContent = 'Место маршрута';
    row.append(legend);
    placeNumber++;
    for (const [key, caption, limit] of [
        ['title', 'Название', 200], ['address', 'Адрес', 500], ['description', 'Описание (необязательно)', 5000],
    ]) {
        const label = document.createElement('label');
        const field = document.createElement(key === 'description' ? 'textarea' : 'input');
        field.id = 'place-' + placeNumber + '-' + key;
        field.name = 'place_' + key;
        field.maxLength = limit;
        if (key !== 'description') {
            field.required = true;
            field.pattern = '.*\\S.*';
        }
        label.htmlFor = field.id;
        label.textContent = caption;
        row.append(label, field);
    }
    const coordinates = [];
    for (const [key, caption, bound] of [
        ['latitude', 'Широта', 90], ['longitude', 'Долгота', 180],
    ]) {
        const label = document.createElement('label');
        const field = document.createElement('input');
        field.type = 'number';
        field.id = 'place-' + placeNumber + '-' + key;
        field.name = 'place_' + key;
        field.min = -bound;
        field.max = bound;
        field.step = 'any';
        field.inputMode = 'decimal';
        label.htmlFor = field.id;
        label.textContent = caption;
        row.append(label, field);
        coordinates.push(field);
    }
    const coordinatesHint = document.createElement('small');
    coordinatesHint.id = 'place-' + placeNumber + '-coordinates-hint';
    coordinatesHint.textContent = 'Координаты необязательны. Если указываете точку, заполните оба поля.';
    row.append(coordinatesHint);
    for (const field of coordinates) {
        field.setAttribute('aria-describedby', coordinatesHint.id);
        field.addEventListener('input', () => {
            const hasCoordinates = coordinates.some(input => input.value !== '' || input.validity.badInput);
            for (const input of coordinates) input.required = hasCoordinates;
        });
    }
    const photoLabel = document.createElement('label');
    const photoInput = document.createElement('input');
    photoInput.type = 'file';
    photoInput.name = 'place_photo';
    photoInput.id = 'place-' + placeNumber + '-photo';
    photoInput.accept = 'image/jpeg,image/png,image/webp';
    photoLabel.htmlFor = photoInput.id;
    photoLabel.textContent = 'Фото места (необязательно, JPEG, PNG или WebP до 5 МБ)';
    photoInput.addEventListener('change', () => {
        const file = photoInput.files[0];
        photoInput.setCustomValidity(file?.size > 5 * 1024 * 1024
            ? 'Размер фотографии должен быть не больше 5 МБ.' : '');
        photoInput.reportValidity();
    });
    row.append(photoLabel, photoInput);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.textContent = 'Убрать место';
    remove.addEventListener('click', () => {
        row.remove();
        addPlace.disabled = false;
        addPlace.focus();
    });
    row.append(remove);
    proposedPlaces.append(row);
    addPlace.disabled = proposedPlaces.childElementCount >= 30;
    row.querySelector('input').focus();
});
excursionForm.addEventListener('reset', () => {
    proposedPlaces.replaceChildren();
    addPlace.disabled = false;
});

handleSubmit(excursionForm, 'Отправляем заявку…', async (fields, status, session) => {
    if (!isCurrent(session)) return;
    const { theme_id: theme, ...data } = fields;
    const rows = Array.from(proposedPlaces.children);
    data.places = rows.map(row => ({
        title: row.elements.place_title.value.trim(),
        address: row.elements.place_address.value.trim(),
        description: row.elements.place_description.value.trim(),
        latitude: row.elements.place_latitude.value === '' ? null : row.elements.place_latitude.valueAsNumber,
        longitude: row.elements.place_longitude.value === '' ? null : row.elements.place_longitude.valueAsNumber,
    }));
    for (const key of Object.keys(data)) {
        if (key.startsWith('place_') || ['photos', 'starts_at', 'seats_total'].includes(key)) delete data[key];
    }
    data.sessions = draftSessions();
    for (const field of ['title', 'description', 'meeting_point_address']) data[field] = data[field].trim();
    if (!data.title || !data.description || !data.meeting_point_address) {
        throw new Error('Укажите название, описание и адрес встречи.');
    }
    for (const field of ['guide_id', 'duration_minutes', 'max_participants']) data[field] = Number(data[field]);
    data.theme_ids = theme ? [Number(theme)] : [];
    const uploads = new FormData();
    for (const photo of excursionForm.elements.photos.files) uploads.append('photos', photo);
    rows.forEach((row, index) => {
        const photo = row.elements.place_photo.files[0];
        if (!photo) return;
        uploads.append('place_photos', photo);
        uploads.append('place_photo_positions', index);
    });
    const hasUploads = uploads.has('photos') || uploads.has('place_photos');
    if (hasUploads) uploads.append('data', JSON.stringify(data));
    const record = await request(hasUploads ? excursionForm.action : '/organizations/excursions', {
        session, data: hasUploads ? uploads : data,
    });
    await session.applicationsReady;
    if (!isCurrent(session)) return;
    applications.prepend(applicationRow(record, session));
    session.signature = null;
    setStatus(applicationStatus, '');
    excursionForm.reset();
    setStatus(status, 'Заявка на экскурсию «' + record.title + '» отправлена администратору.');
});

window.addEventListener('hashchange', openRegistrationFromLink);
document.addEventListener('account-state', event => updateWorkspace(event.detail));
updateWorkspace(getAccountState());
