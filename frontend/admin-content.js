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
