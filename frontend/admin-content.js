import { adminRequest } from './admin-api.js';
import { refreshRouteCandidates } from './admin-route.js';
import { actionButton, actionGroup, appendRow, openDialog, setStatus } from './admin-ui.js';

const rows = document.querySelector('#place-rows');
const region = document.querySelector('#places-region');
const status = document.querySelector('#places-status');
const search = document.querySelector('#admin-place-search');
let places = [];

function renderPlaces(message = '') {
    const term = search.value.trim().toLocaleLowerCase('ru-RU');
    const matches = places.filter(place => place.title.toLocaleLowerCase('ru-RU').includes(term));
    rows.replaceChildren();
    for (const place of matches) {
        appendRow(rows, [
            place.title, place.address, place.slug,
            actionGroup(
                actionButton('Редактировать', () => editPlace(place)),
                actionButton('Удалить', () => deletePlace(place), true),
            ),
        ]);
    }
    region.hidden = !matches.length;
    setStatus(status, message || (matches.length ? '' : term ? 'Места не найдены.' : 'Мест пока нет.'));
}

export async function loadPlaces(message = '') {
    setStatus(status, 'Загружаем места…');
    try {
        places = await adminRequest('content/places');
        renderPlaces(message);
    } catch (error) {
        region.hidden = true;
        setStatus(status, error.message, true);
    }
}

async function editPlace(place) {
    const fields = document.querySelector('#place-fields').content.cloneNode(true);
    try {
        const excursions = await adminRequest('content/excursions');
        fields.querySelector('[name="excursion_id"]').replaceChildren(
            new Option('Без привязки', ''),
            ...excursions.map(tour => new Option(tour.title + ' · ' + tour.organization_name, tour.id)),
        );
    } catch (error) {
        setStatus(status, error.message, true);
        return;
    }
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
            const saved = await adminRequest(path, { method: place ? 'PATCH' : 'POST', body });
            await Promise.all([loadPlaces('Место сохранено.'), refreshRouteCandidates(saved)]);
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
            await Promise.all([loadPlaces('Место удалено.'), refreshRouteCandidates()]);
        },
    });
}

document.querySelector('#add-place').addEventListener('click', () => editPlace());
search.addEventListener('input', () => renderPlaces());
