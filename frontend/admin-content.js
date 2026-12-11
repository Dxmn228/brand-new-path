import { adminRequest } from './admin-api.js';
import { actionButton, actionGroup, appendRow, openDialog, setStatus } from './admin-ui.js';

const rows = document.querySelector('#place-rows');
const region = document.querySelector('#places-region');
const status = document.querySelector('#places-status');

export async function loadPlaces(message = '') {
    setStatus(status, 'Загружаем места…');
    try {
        const places = await adminRequest('content/places');
        rows.replaceChildren();
        for (const place of places) {
            appendRow(rows, [
                place.title, place.address, place.slug,
                actionGroup(
                    actionButton('Редактировать', () => editPlace(place)),
                    actionButton('Удалить', () => deletePlace(place), true),
                ),
            ]);
        }
        region.hidden = !places.length;
        setStatus(status, message || (places.length ? '' : 'Мест пока нет.'));
    } catch (error) {
        region.hidden = true;
        setStatus(status, error.message, true);
    }
}

function editPlace(place) {
    const fields = document.querySelector('#place-fields').content.cloneNode(true);
    if (place) {
        for (const field of fields.querySelectorAll('[name]')) {
            field.value = place[field.name] ?? '';
        }
    }

    openDialog({
        title: place ? 'Редактировать место' : 'Добавить место',
        label: 'Сохранить',
        content: fields,
        async action(data) {
            const body = Object.fromEntries(data);
            body.latitude = Number(body.latitude);
            body.longitude = Number(body.longitude);
            body.excursion_id = body.excursion_id ? Number(body.excursion_id) : null;
            const path = place ? 'content/places/' + place.id : 'content/places';
            await adminRequest(path, { method: place ? 'PATCH' : 'POST', body });
            await loadPlaces('Место сохранено.');
        },
    });
}

function deletePlace(place) {
    openDialog({
        title: 'Удалить место?',
        label: 'Удалить',
        content: 'Место «' + place.title + '» будет удалено из каталога.',
        async action() {
            await adminRequest('content/places/' + place.id, { method: 'DELETE' });
            await loadPlaces('Место удалено.');
        },
    });
}

document.querySelector('#add-place').addEventListener('click', () => editPlace());

for (const form of document.querySelectorAll('[data-content-form]')) {
    form.addEventListener('submit', async event => {
        event.preventDefault();
        const data = new FormData(form);
        const id = data.get('id');
        data.delete('id');
        const body = {};
        for (const [key, value] of data) {
            if (!value.trim()) continue;
            body[key] = key === 'is_published' ? value === 'true'
                : key === 'guide_id' ? Number(value) : value.trim();
        }
        const message = form.querySelector('[role="status"]');
        if (!Object.keys(body).length) {
            setStatus(message, 'Укажи хотя бы одно изменение.', true);
            return;
        }
        const button = form.querySelector('button');
        button.disabled = true;
        setStatus(message, 'Сохраняем изменения…');
        try {
            await adminRequest('content/' + form.dataset.contentForm + '/' + id, { method: 'PATCH', body });
            setStatus(message, 'Изменения сохранены.');
        } catch (error) {
            setStatus(message, error.message, true);
        } finally {
            button.disabled = false;
        }
    });
}
