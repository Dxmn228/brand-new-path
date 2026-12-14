import { routeLinks, savedRoute } from './openstreetmap.js';

const profiles = {
    foot: 'Пешком',
    car: 'На автомобиле',
    bike: 'На велосипеде',
};

function validPoint(pair) {
    return Array.isArray(pair) && pair.length === 2 && pair.every((value, index) =>
        value != null && String(value).trim() && Math.abs(Number(value)) <= (index ? 180 : 90));
}

function itinerary(tour, stops) {
    const saved = savedRoute(tour.route_url);
    if (saved) {
        const params = new URL(saved).searchParams;
        const points = params.get('route').split(';').map(pair => pair.split(','));
        const engine = params.get('engine') || '';
        const mode = /bike|bicycle/.test(engine) ? 'bike' : /car|auto/.test(engine) ? 'car' : 'foot';
        if (points.every(validPoint)) return { points: points.map(pair => pair.map(Number)), mode };
    }

    const points = stops.map(stop => [stop.latitude, stop.longitude]).filter(validPoint);
    const meeting = [tour.meeting_lat, tour.meeting_lng];
    if (points.length === 1 && validPoint(meeting)) points.unshift(meeting);
    const mode = Object.hasOwn(profiles, tour.travel_mode) ? tour.travel_mode : 'foot';
    return { points: points.map(pair => pair.map(Number)), mode };
}

// Space requests to the public OSRM service and reuse identical routes on this page.
const routes = new Map();
let nextRequest = Promise.resolve();

function getRoute(points, mode) {
    const path = points.map(([lat, lon]) => lon + ',' + lat).join(';');
    const url = 'https://routing.openstreetmap.de/routed-' + mode + '/route/v1/driving/' + path
        + '?overview=full&geometries=geojson&steps=false';
    if (routes.has(url)) return routes.get(url);
    const request = nextRequest.then(async () => {
        const controller = AbortSignal.timeout ? null : new AbortController();
        const signal = controller?.signal ?? AbortSignal.timeout(15000);
        const timer = controller && setTimeout(() => controller.abort(), 15000);
        try {
            const response = await fetch(url, { signal });
            if (!response.ok) throw new Error('OSRM ' + response.status);
            const data = await response.json();
            const route = data.routes?.[0];
            const coordinates = route?.geometry?.coordinates;
            if (data.code !== 'Ok' || !Array.isArray(coordinates) || coordinates.length < 2
                || !coordinates.every(point => Array.isArray(point) && validPoint([...point].reverse()))
                || !Number.isFinite(route.distance) || route.distance < 0) {
                throw new Error('Invalid OSRM route');
            }
            return route;
        } finally {
            clearTimeout(timer);
        }
    });
    nextRequest = nextRequest.then(() => new Promise(resolve => setTimeout(resolve, 1100)));
    routes.set(url, request);
    request.catch(() => routes.delete(url));
    return request;
}

const tileSize = 256;

// Project coordinates into the same Web Mercator tile grid used by OpenStreetMap.
function project([lat, lon]) {
    const latitude = Math.max(-85.05112878, Math.min(85.05112878, lat));
    const y = (1 - Math.asinh(Math.tan(latitude * Math.PI / 180)) / Math.PI) / 2;
    return [(lon + 180) / 360, y];
}

function mapView(points, width, height) {
    const xs = points.map(([x]) => x);
    const ys = points.map(([, y]) => y);
    const left = Math.min(...xs);
    const right = Math.max(...xs);
    const top = Math.min(...ys);
    const bottom = Math.max(...ys);
    const zoom = Math.max(0, Math.min(16, Math.floor(Math.log2(Math.min(
        (width - 48) / (tileSize * (right - left)),
        (height - 48) / (tileSize * (bottom - top)),
    )))));
    const scale = tileSize * 2 ** zoom;
    return {
        zoom,
        scale,
        x: (left + right) * scale / 2 - width / 2,
        y: (top + bottom) * scale / 2 - height / 2,
    };
}

function drawTiles(layer, view, width, height) {
    const limit = 2 ** view.zoom;
    const tiles = document.createDocumentFragment();
    for (let y = Math.max(0, Math.floor(view.y / tileSize)); y < limit && y * tileSize < view.y + height; y++) {
        for (let x = Math.floor(view.x / tileSize); x * tileSize < view.x + width; x++) {
            const column = ((x % limit) + limit) % limit;
            const tile = document.createElement('img');
            tile.alt = '';
            tile.width = tileSize;
            tile.height = tileSize;
            tile.decoding = 'async';
            tile.style.left = (x * tileSize - view.x) + 'px';
            tile.style.top = (y * tileSize - view.y) + 'px';
            tile.src = 'https://tile.openstreetmap.org/' + view.zoom + '/' + column + '/' + y + '.png';
            tiles.append(tile);
        }
    }
    layer.replaceChildren(tiles);
}

function drawRoute(canvas, view, width, height, stops, line, schematic) {
    const ratio = window.devicePixelRatio || 1;
    canvas.width = width * ratio;
    canvas.height = height * ratio;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(ratio, ratio);
    const pixel = ([x, y]) => [x * view.scale - view.x, y * view.scale - view.y];
    if (line.length) {
        ctx.beginPath();
        ctx.moveTo(...pixel(line[0]));
        for (const point of line.slice(1)) ctx.lineTo(...pixel(point));
        ctx.lineJoin = ctx.lineCap = 'round';
        ctx.setLineDash(schematic ? [8, 8] : []);
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 8;
        ctx.stroke();
        ctx.strokeStyle = '#64329b';
        ctx.lineWidth = 5;
        ctx.stroke();
        ctx.setLineDash([]);
    }
    ctx.font = 'bold 13px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    stops.forEach((point, index) => {
        const [x, y] = pixel(point);
        ctx.beginPath();
        ctx.arc(x, y, 13, 0, 2 * Math.PI);
        ctx.fillStyle = '#77144f';
        ctx.fill();
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.fillStyle = '#fff';
        ctx.fillText(String(index + 1), x, y);
    });
}

async function showMap(container, caption, points, mode, tour) {
    const tiles = document.createElement('div');
    const canvas = document.createElement('canvas');
    container.append(tiles, canvas);
    const stops = points.map(project);
    let line = stops;
    let schematic = true;
    function render() {
        const { clientWidth: width, clientHeight: height } = container;
        if (width <= 48 || height <= 48) return;
        const view = mapView(schematic ? stops : [...stops, ...line], width, height);
        drawTiles(tiles, view, width, height);
        drawRoute(canvas, view, width, height, stops, line, schematic);
    }
    caption.textContent = 'Загружаем маршрут. Пока показана схема остановок.';
    render();
    if ('ResizeObserver' in window) {
        new ResizeObserver(render).observe(container);
    } else {
        window.addEventListener('resize', render);
    }

    try {
        const route = await getRoute(points, mode);
        line = route.geometry.coordinates.map(([lon, lat]) => project([lat, lon]));
        schematic = false;
        const km = (route.distance / 1000).toLocaleString('ru-RU', { maximumFractionDigits: 2 });
        caption.textContent = 'Маршрут · ' + profiles[mode] + ' · ' + km + ' км';
    } catch {
        caption.textContent = 'Точный маршрут временно недоступен. Пунктир показывает порядок остановок.';
        const stopsForLinks = points.map(([latitude, longitude]) => ({ latitude, longitude }));
        for (const { title, href } of routeLinks(stopsForLinks, { ...tour, travel_mode: mode })) {
            const link = document.createElement('a');
            link.href = href;
            link.textContent = title;
            caption.append(' · ', link);
        }
        return;
    }
    render();
}

export function addRouteMap(card, tour, stops) {
    const { points, mode } = itinerary(tour, stops);
    if (new Set(points.map(pair => pair.join(','))).size < 2) return;
    const figure = document.createElement('figure');
    figure.className = 'catalog-route';
    const caption = document.createElement('figcaption');
    caption.textContent = 'Маршрут экскурсии';
    const container = document.createElement('div');
    container.className = 'route-map';
    container.setAttribute('role', 'region');
    container.setAttribute('aria-label', 'Карта маршрута «' + tour.title + '»');
    const credits = document.createElement('small');
    credits.className = 'route-map-credits';
    const source = document.createElement('a');
    source.href = 'https://www.openstreetmap.org/copyright';
    source.textContent = '© OpenStreetMap';
    credits.append(source, ' · OSRM / FOSSGIS');
    figure.append(caption, container, credits);
    card.append(figure);

    function load() {
        showMap(container, caption, points, mode, tour).catch(() => {
            container.hidden = true;
            caption.textContent = 'Не удалось загрузить карту маршрута.';
        });
    }
    if (!('IntersectionObserver' in window)) return load();
    const observer = new IntersectionObserver(entries => {
        if (!entries.some(entry => entry.isIntersecting)) return;
        observer.disconnect();
        load();
    });
    observer.observe(container);
}
