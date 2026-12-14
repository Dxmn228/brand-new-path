import { markerUrl, routeLinks, savedRoute } from './openstreetmap.js';
import { adminRequest } from './admin-api.js';

const places = document.querySelector('#route-places');
const links = document.querySelector('#route-links');
const route = document.querySelector('#route-url');
const preview = document.querySelector('#route-preview');
const decision = document.querySelector('#application-status');
const searchField = document.querySelector('#route-place-search');
const option = document.querySelector('#route-place-option');
const addPlace = document.querySelector('#add-route-place');
const status = document.querySelector('#route-place-status');
let excursion;
let stops = [];
let available = [];
const added = new Set();
const removed = new Set();
let originalRoute;
let candidateRequest = 0;

function externalLink(title, href) {
    const link = document.createElement('a');
    link.textContent = title + ' ↗';
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.href = href;
    return link;
}

function coordinate(row, place, key, labelText, bound) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'number';
    input.name = 'point_' + place.id + '_' + key;
    input.id = input.name;
    input.min = -bound;
    input.max = bound;
    input.step = 'any';
    input.defaultValue = place[key] ?? '';
    label.htmlFor = input.id;
    label.append(labelText, input);
    row.append(label);
    return input;
}

function createStop(place) {
    const panel = document.createElement('div');
    panel.className = 'admin-form';
    const title = document.createElement('strong');
    title.textContent = place.title;
    const search = new URL('https://www.openstreetmap.org/search');
    search.searchParams.set('query', place.address || place.title);
    const row = document.createElement('div');
    row.className = 'coordinate-fields';
    const latitude = coordinate(row, place, 'latitude', 'Широта', 90);
    const longitude = coordinate(row, place, 'longitude', 'Долгота', 180);
    const marker = externalLink('Проверить точку', search.href);
    latitude.readOnly = longitude.readOnly = place.excursion_id !== excursion.id;
    const address = externalLink(place.address || 'Найти адрес', search.href);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'admin-button secondary danger';
    remove.textContent = 'Убрать из экскурсии';
    remove.setAttribute('aria-label', 'Убрать из экскурсии: ' + place.title);
    const stop = { id: place.id, latitude, longitude, marker };
    remove.addEventListener('click', () => {
        if (!added.size && !removed.size) originalRoute = route.value;
        if (added.delete(place.id)) {
            stops = stops.filter(item => item !== stop);
            panel.remove();
            searchField.focus();
        } else {
            const undo = removed.delete(place.id);
            if (!undo) removed.add(place.id);
            latitude.disabled = longitude.disabled = row.hidden = address.hidden = !undo;
            remove.textContent = undo ? 'Убрать из экскурсии' : 'Вернуть в экскурсию';
            remove.setAttribute('aria-label', remove.textContent + ': ' + place.title);
        }
        updateRouteAfterPlaceChange();
        status.textContent = removed.has(place.id)
            ? 'Место будет убрано после сохранения экскурсии.'
            : 'Обновлён список мест. Сохраните экскурсию, чтобы применить изменения.';
    });
    panel.append(title, address, row, marker, remove);
    places.append(panel);
    return stop;
}

function updateLinks() {
    const points = [];
    const activeStops = stops.filter(stop => !removed.has(stop.id));
    for (const stop of stops) if (removed.has(stop.id)) stop.marker.hidden = true;
    for (const { latitude, longitude, marker } of activeStops) {
        latitude.required = decision.value === 'published' || longitude.value !== '' || latitude.defaultValue !== '';
        longitude.required = decision.value === 'published' || latitude.value !== '' || longitude.defaultValue !== '';
        marker.hidden = !latitude.value || !longitude.value || !latitude.validity.valid || !longitude.validity.valid;
        if (marker.hidden) continue;
        const point = { latitude: latitude.valueAsNumber, longitude: longitude.valueAsNumber };
        marker.href = markerUrl(point);
        points.push(point);
    }
    links.replaceChildren();
    const routes = points.length === activeStops.length ? routeLinks(points, { ...excursion, route_url: null }) : [];
    for (const {title, href} of routes) {
        const link = externalLink(title, href);
        link.className = 'admin-button';
        links.append(link);
    }
    if (!routes.length) {
        links.append(externalLink('Открыть OpenStreetMap', 'https://www.openstreetmap.org/directions'));
    }
}

function checkUrl() {
    const href = savedRoute(route.value);
    preview.hidden = !href;
    if (href) preview.href = href;
    else preview.removeAttribute('href');
    route.setCustomValidity(route.value && !href ? 'Скопируйте полную ссылку на построенный маршрут OpenStreetMap.' : '');
}

function filterPlaces() {
    const term = searchField.value.trim().toLocaleLowerCase('ru-RU');
    const selected = option.value;
    const assigned = new Set(stops.map(stop => stop.id));
    const matches = available.filter(place => place.excursion_id !== excursion.id
        && !assigned.has(place.id) && place.title.toLocaleLowerCase('ru-RU').includes(term));
    option.replaceChildren(new Option(matches.length ? 'Выберите место' : 'Нет подходящих мест', ''),
        ...matches.map(place => new Option(place.title + ' · ' + place.address, place.id)));
    option.disabled = !matches.length;
    if (matches.some(place => String(place.id) === selected)) option.value = selected;
    addPlace.disabled = !option.value;
}

export async function refreshRouteCandidates(savedPlace) {
    if (!excursion) return;
    if (savedPlace?.excursion_id === excursion.id && !stops.some(stop => stop.id === savedPlace.id)) {
        stops.push(createStop(savedPlace));
        updateLinks();
    }
    const request = ++candidateRequest;
    try {
        const candidates = await adminRequest('content/places?route_candidates=true');
        if (request !== candidateRequest) return;
        available = candidates;
        filterPlaces();
    } catch (error) {
        if (request === candidateRequest) status.textContent = error.message;
    }
}

export function showRoute(tour, records, candidates) {
    candidateRequest++;
    excursion = tour;
    originalRoute = route.value;
    available = candidates;
    added.clear();
    removed.clear();
    searchField.value = '';
    status.textContent = '';
    places.replaceChildren();
    stops = records.map(createStop);
    filterPlaces();
    updateLinks();
    checkUrl();
}

export function changedCoordinates(values, original) {
    return stops.filter(({latitude, longitude}) =>
        !latitude.disabled && !latitude.readOnly && (values.get(latitude.name) !== original.get(latitude.name) ||
        values.get(longitude.name) !== original.get(longitude.name))
    ).map(({id, latitude, longitude}) => ({
        id, latitude: latitude.valueAsNumber, longitude: longitude.valueAsNumber,
    }));
}

export function addedRoutePlaces() {
    return [...added];
}

export function removedRoutePlaces() {
    return [...removed];
}

function updateRouteAfterPlaceChange() {
    route.value = added.size || removed.size ? '' : originalRoute;
    checkUrl();
    updateLinks();
    filterPlaces();
}

searchField.addEventListener('input', filterPlaces);
option.addEventListener('change', () => { addPlace.disabled = !option.value; });
addPlace.addEventListener('click', () => {
    const place = available.find(item => String(item.id) === option.value);
    if (!place || added.has(place.id)) return;
    if (!added.size && !removed.size) originalRoute = route.value;
    added.add(place.id);
    stops.push(createStop(place));
    updateRouteAfterPlaceChange();
    searchField.focus();
    status.textContent = 'Место «' + place.title + '» добавлено в маршрут. Сохраните экскурсию.';
});

places.addEventListener('input', updateLinks);
decision.addEventListener('change', updateLinks);
route.addEventListener('input', checkUrl);
