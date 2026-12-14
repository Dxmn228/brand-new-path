const dialog = document.querySelector('#organization-excursion-dialog');
const heading = document.querySelector('#organization-excursion-dialog-title');
const editForm = document.querySelector('#organization-edit-excursion');
const deleteForm = document.querySelector('#organization-delete-excursion');
const feedback = document.querySelector('#organization-excursion-feedback');
const cancel = dialog.querySelector('[method="dialog"] button');
const numberFields = new Set(['duration_minutes', 'max_participants', 'guide_id']);
let operation;

function showFeedback(message, error = false) {
    feedback.textContent = message;
    feedback.dataset.error = String(error);
    if (error) feedback.focus();
}

function open(record, options, editing) {
    if (dialog.open) return;
    const current = {
        ...options,
        path: '/organizations/excursions/' + record.id,
        record,
    };
    operation = current;
    heading.textContent = (editing ? 'Редактировать «' : 'Удалить «') + record.title + (editing ? '»' : '»?');
    editForm.hidden = true;
    deleteForm.hidden = editing;
    showFeedback(editing ? 'Загружаем экскурсию…' : '');
    dialog.showModal();
    if (editing) loadFields(current);
}

async function loadFields(current) {
    try {
        const [tour, guides, themes] = await Promise.all([
            current.request(current.path),
            current.request('/organizations/guides'),
            current.request('/themes'),
        ]);
        if (operation !== current || !dialog.open) return;
        const guide = editForm.elements.guide_id;
        const options = guides.filter(item => item.is_published || item.id === tour.guide.id);
        guide.replaceChildren(...options.map(item => new Option(item.full_name, item.id)));
        const themeOptions = new Map([...themes, ...tour.themes].map(item => [item.id, item.name]));
        const selectedThemes = new Set(tour.themes.map(item => item.id));
        editForm.elements.theme_ids.replaceChildren(...Array.from(themeOptions, ([id, name]) =>
            new Option(name, id, false, selectedThemes.has(id))));
        for (const field of editForm.elements) {
            if (!field.name || field.name === 'theme_ids') continue;
            field.value = (field === guide ? tour.guide.id : tour[field.name]) ?? '';
        }
        current.original = new FormData(editForm);
        showFeedback('');
        editForm.hidden = false;
        editForm.elements.title.focus();
    } catch (error) {
        if (operation === current && dialog.open) showFeedback(error.message, true);
    }
}

function editPayload(original) {
    const values = new FormData(editForm);
    const body = {};
    for (const [field, value] of values) {
        if (field === 'theme_ids' || original.get(field) === value) continue;
        body[field] = numberFields.has(field) ? Number(value) : value.trim() || null;
    }
    const themes = values.getAll('theme_ids');
    if (themes.join() !== original.getAll('theme_ids').join()) body.theme_ids = themes.map(Number);
    return body;
}

async function submit(form, editing) {
    const current = operation;
    if (!current || cancel.disabled) return;
    const data = editing ? editPayload(current.original) : undefined;
    if (editing && !Object.keys(data).length) {
        showFeedback('Изменений нет.');
        return;
    }
    const button = form.querySelector('button[type="submit"]');
    button.disabled = cancel.disabled = true;
    showFeedback(editing ? 'Сохраняем изменения…' : 'Удаляем экскурсию…');
    try {
        const result = await current.request(current.path, { method: editing ? 'PATCH' : 'DELETE', data });
        if (operation !== current || !dialog.open) return;
        dialog.close();
        await current.onComplete(result);
    } catch (error) {
        if (operation === current && dialog.open) showFeedback(error.message, true);
    } finally {
        button.disabled = cancel.disabled = false;
    }
}

editForm.addEventListener('submit', event => {
    event.preventDefault();
    submit(editForm, true);
});
deleteForm.addEventListener('submit', event => {
    event.preventDefault();
    submit(deleteForm, false);
});
dialog.addEventListener('cancel', event => {
    if (cancel.disabled) event.preventDefault();
});

export function closeExcursionEditor() {
    operation = null;
    if (dialog.open) dialog.close();
}

export function excursionActions(record, options) {
    const actions = document.createElement('div');
    actions.className = 'organization-excursion-actions';
    for (const [label, editing] of [['Редактировать экскурсию', true], ['Удалить экскурсию', false]]) {
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'quick-buy';
        button.textContent = label;
        button.setAttribute('aria-haspopup', 'dialog');
        button.addEventListener('click', () => open(record, options, editing));
        actions.append(button);
    }
    return actions;
}
