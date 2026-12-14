const origin = 'https://www.openstreetmap.org';

export function markerUrl({ latitude, longitude }) {
    const map = new URL(origin);
    map.searchParams.set('mlat', latitude);
    map.searchParams.set('mlon', longitude);
    map.hash = 'map=16/' + latitude + '/' + longitude;
    return map.href;
}

export function savedRoute(value) {
    if (!value) return null;
    try {
        const url = new URL(value);
        const trusted = [origin, 'https://openstreetmap.org'].some(host =>
            'Origin' in globalThis ? Origin.from(url).isSameOrigin(Origin.from(host)) : url.origin === host);
        if (!trusted || url.username || url.password || !['/directions', '/directions/'].includes(url.pathname)) return null;
        const points = url.searchParams.get('route')?.split(';');
        if (!points || points.length < 2) return null;
        return url.href;
    } catch {
        return null;
    }
}

export function routeLinks(points, tour) {
    const links = [];
    const saved = savedRoute(tour.route_url);
    if (saved) links.push({ title: 'Маршрут на OpenStreetMap', href: saved });
    if (saved && points.length <= 2) return links;
    if (points.length === 1 && tour.meeting_lat != null && tour.meeting_lng != null) {
        points = [{ latitude: tour.meeting_lat, longitude: tour.meeting_lng }, ...points];
    }
    for (let i = 1; i < points.length; i++) {
        const coordinates = [points[i - 1], points[i]].map(p => p.latitude + ',' + p.longitude);
        if (coordinates[0] === coordinates[1]) continue;
        const url = new URL('/directions', origin);
        const mode = ['car', 'foot', 'bike'].includes(tour.travel_mode) ? tour.travel_mode : 'foot';
        url.searchParams.set('engine', 'fossgis_osrm_' + mode);
        url.searchParams.set('route', coordinates.join(';'));
        const title = points.length > 2 ? 'OpenStreetMap · ' + i + ' → ' + (i + 1) : 'Маршрут на OpenStreetMap';
        links.push({ title, href: url.href });
    }
    return links;
}
