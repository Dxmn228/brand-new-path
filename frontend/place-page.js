import { assetUrl, excursionLink, getCatalogData } from './catalog-data.js';

const status = document.querySelector('#place-status');
const content = document.querySelector('#place-content');
const slug = new URLSearchParams(location.search).get('slug');

function renderMap(place) {
    const { latitude, longitude } = place;
    const embed = new URL('https://www.openstreetmap.org/export/embed.html');
    embed.searchParams.set('bbox', [longitude - .006, latitude - .003, longitude + .006, latitude + .003].join(','));
    embed.searchParams.set('layer', 'mapnik');
    embed.searchParams.set('marker', latitude + ',' + longitude);
    const iframe = document.querySelector('.place-map');
    iframe.title = 'OpenStreetMap — ' + place.title;
    iframe.src = embed.href;

    const map = new URL('https://www.openstreetmap.org/');
    map.searchParams.set('mlat', latitude);
    map.searchParams.set('mlon', longitude);
    map.hash = 'map=16/' + latitude + '/' + longitude;
    document.querySelector('.place-location a').href = map.href;
}

async function loadPlace() {
    status.textContent = 'Загружаем место…';
    try {
        if (!slug) throw new Error('Место не найдено.');
        const place = await getCatalogData('/places/' + encodeURIComponent(slug));
        document.title = place.title + ' — Новый путь';
        document.querySelector('.place-copy h1').textContent = place.title;
        document.querySelector('.place-copy p').textContent = place.description;
        document.querySelector('.place-location p').textContent = place.address;
        const photo = document.querySelector('.place-photo');
        const source = assetUrl(place.photo_url);
        if (source) {
            photo.addEventListener('error', () => { photo.hidden = true; }, { once: true });
            photo.src = source;
            photo.hidden = false;
        }
        if (place.excursion) {
            const link = document.querySelector('.place-tour a');
            link.href = excursionLink(place.excursion.id);
            link.textContent = place.excursion.title;
            link.parentElement.hidden = false;
        }
        renderMap(place);
        content.hidden = false;
        status.textContent = '';
    } catch (error) {
        status.textContent = error.message;
    }
}

loadPlace();
