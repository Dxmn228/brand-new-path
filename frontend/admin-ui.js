const dialog = document.querySelector('#admin-dialog');
const form = document.querySelector('#dialog-form');
const fields = document.querySelector('#dialog-fields');
const submit = document.querySelector('#dialog-submit');
const cancel = document.querySelector('#close-dialog');
const dialogStatus = document.querySelector('#dialog-status');
let submitAction;
let afterSuccess;

export function setStatus(element, message, error = false) {
    element.textContent = message;
    element.toggleAttribute('data-error', error);
}

export function actionButton(label, action, danger = false) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'admin-button secondary' + (danger ? ' danger' : '');
    button.textContent = label;
    button.addEventListener('click', action);
    return button;
}

export function appendRow(table, values) {
    const row = table.insertRow();
    for (const [index, value] of values.entries()) {
        const cell = document.createElement(index ? 'td' : 'th');
        if (!index) cell.scope = 'row';
        cell.append(value == null || value === '' ? '—' : value);
        row.append(cell);
    }
}

export function detailCell(primary, detail, className = 'cell-detail') {
    const cell = document.createElement('span');
    cell.append(primary ?? '—');
    if (detail) {
        const secondary = document.createElement('span');
        secondary.className = className;
        secondary.textContent = detail;
        cell.append(secondary);
    }
    return cell;
}

export function actionGroup(...buttons) {
    const group = document.createElement('div');
    group.className = 'cell-actions';
    group.append(...buttons);
    return group;
}

export function openDialog({ title, label, content, action, danger = false, onSuccess }) {
    document.querySelector('#dialog-title').textContent = title;
    fields.replaceChildren(content);
    submit.textContent = label;
    submit.classList.toggle('danger', danger);
    setStatus(dialogStatus, '');
    submitAction = action;
    afterSuccess = onSuccess;
    dialog.showModal();
    (fields.querySelector('input, textarea, select') || cancel).focus();
}

cancel.addEventListener('click', () => dialog.close());
dialog.addEventListener('close', () => {
    if (!dialog.open) fields.replaceChildren();
});
dialog.addEventListener('cancel', event => {
    if (submit.disabled) event.preventDefault();
});
form.addEventListener('submit', async event => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    cancel.disabled = true;
    setStatus(dialogStatus, 'Сохраняем изменения…');
    try {
        await submitAction(new FormData(form));
    } catch (error) {
        setStatus(dialogStatus, error.message, true);
        return;
    } finally {
        submit.disabled = false;
        cancel.disabled = false;
    }
    dialog.close();
    await afterSuccess?.();
});
