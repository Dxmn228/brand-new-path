import { adminRequest } from './admin-api.js';
import { openDialog, setStatus } from './admin-ui.js';
import { assetUrl } from './catalog-data.js';

const select = document.querySelector('#admin-guide');
const form = document.querySelector('#edit-guide-form');
const message = document.querySelector('#guide-editor-status');
const preview = document.querySelector('#guide-preview');
const publication = form.elements.is_published;
const publicationNotice = document.querySelector('#guide-organization-publication');
const photo = form.elements.photo;
const submit = form.querySelector('button[type="submit"]');
const remove = document.querySelector('#delete-guide');
let guides = new Map();
let request;
let photoRequest;
let objectUrl;

function guideLabel(guide) {
    const status = guide.is_published && guide.organization_is_active ? 'Опубликован' : 'Снят с публикации';
    return guide.full_name + ' · ' + guide.organization_name + ' · ' + status;
}

async function showPhoto(guide, file) {
    photoRequest?.abort();
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    preview.hidden = true;
    preview.removeAttribute('src');
    let source = assetUrl(guide.photo_url);
    if (!file && source === location.origin + '/site-media/guides/' + guide.id) {
        const controller = new AbortController();
        photoRequest = controller;
        try {
            file = await adminRequest('content/guides/' + guide.id + '/photo', { signal: controller.signal });
            if (controller.signal.aborted) return;
        } catch {
            if (!controller.signal.aborted) setStatus(message, 'Не удалось загрузить фото гида.', true);
            return;
        }
    }
    if (file) {
        objectUrl = URL.createObjectURL(file);
        source = objectUrl;
    }
    if (source) {
        preview.src = source;
        preview.hidden = false;
    }
}

function showGuide() {
    const guide = guides.get(select.value);
    form.hidden = !guide;
    form.reset();
    photo.setCustomValidity('');
    setStatus(message, '');
    if (!guide) return;
    for (const field of form.querySelectorAll('[name]:not([type=file])')) {
        field.value = guide[field.name] ?? '';
    }
    publication.value = String(guide.is_published && guide.organization_is_active);
    publication.disabled = !guide.organization_is_active;
    publicationNotice.hidden = guide.organization_is_active;
    showPhoto(guide);
}

export async function loadGuides(success = '') {
    if (submit.disabled) return;
    request?.abort();
    photoRequest?.abort();
    const controller = new AbortController();
    request = controller;
    select.disabled = form.hidden = true;
    setStatus(message, 'Загружаем гидов…');
    try {
        const records = await adminRequest('content/guides', { signal: controller.signal });
        if (controller.signal.aborted) return;
        guides = new Map(records.map(guide => [String(guide.id), guide]));
        const previous = select.value;
        select.replaceChildren(new Option('Выберите гида', ''), ...records.map(guide => new Option(guideLabel(guide), guide.id)));
        if (guides.has(previous)) select.value = previous;
        showGuide();
        select.disabled = !records.length;
        setStatus(message, success || (records.length ? '' : 'Гидов пока нет.'));
    } catch (error) {
        if (!controller.signal.aborted) setStatus(message, error.message, true);
    }
}

select.addEventListener('change', showGuide);
remove.addEventListener('click', () => {
    const guide = guides.get(select.value);
    if (!guide || submit.disabled) return;
    openDialog({
        title: 'Удалить гида?',
        label: 'Удалить гида',
        content: 'Профиль гида «' + guide.full_name + '» будет удалён из базы. Восстановить его будет невозможно.',
        danger: true,
        action: () => adminRequest('content/guides/' + guide.id, { method: 'DELETE' }),
        async onSuccess() {
            document.querySelector('#edit-excursion-form select[name=guide_id] option[value="' + guide.id + '"]')?.remove();
            await loadGuides('Гид удалён.');
            (select.disabled ? document.querySelector('#edit-guide-title') : select).focus();
        },
    });
});
photo.addEventListener('change', () => {
    const file = photo.files[0];
    photo.setCustomValidity(file?.size > 5 * 1024 * 1024 ? 'Выберите фотографию до 5 МБ.' : '');
    showPhoto(guides.get(select.value), photo.reportValidity() ? file : null);
});

form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    const guide = guides.get(select.value);
    const fields = form.elements;
    const changes = {
        full_name: fields.full_name.value.trim(),
        bio: fields.bio.value.trim() || null,
        experience_years: fields.experience_years.value === '' ? null : fields.experience_years.valueAsNumber,
    };
    if (!publication.disabled) changes.is_published = publication.value === 'true';
    const file = photo.files[0];
    let body = changes;
    if (file) {
        body = new FormData();
        body.append('data', JSON.stringify(changes));
        body.append('photo', file);
    }
    submit.disabled = select.disabled = true;
    setStatus(message, 'Сохраняем изменения…');
    try {
        const path = 'content/guides/' + guide.id + (file ? '/with-photo' : '');
        const saved = await adminRequest(path, { method: 'PATCH', body });
        Object.assign(guide, saved);
        select.selectedOptions[0].textContent = guideLabel(guide);
        const option = document.querySelector('#edit-excursion-form select[name=guide_id] option[value="' + guide.id + '"]');
        if (option) {
            option.textContent = guide.full_name + (guide.is_published && guide.organization_is_active ? '' : ' (снят с публикации)');
        }
        showGuide();
        setStatus(message, 'Данные гида сохранены.');
    } catch (error) {
        setStatus(message, error.message, true);
    } finally {
        submit.disabled = select.disabled = false;
    }
});
