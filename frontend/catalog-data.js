const currency = new Intl.NumberFormat('ru-RU', {
    style: 'currency', currency: 'RUB', maximumFractionDigits: 2,
});

export async function getCatalogData(path) {
    const response = await fetch(path);
    if (!response.ok) {
        const error = new Error(response.status === 404 ? 'Запись не найдена.' : 'Не удалось загрузить данные.');
        error.status = response.status;
        throw error;
    }
    return response.json();
}

export function getExcursions(params = new URLSearchParams()) {
    return getCatalogData('/excursions?' + params);
}

export function getExcursion(id) {
    return getCatalogData('/excursions/' + encodeURIComponent(id));
}

export function excursionLink(id) {
    return new URL('excursions.html?id=' + encodeURIComponent(id), import.meta.url).href;
}

export function assetUrl(source) {
    if (!source) return null;
    try {
        const url = new URL(source, import.meta.url);
        return ['http:', 'https:'].includes(url.protocol) ? url.href : null;
    } catch {
        return null;
    }
}

export function ticketTotal(tour, quantity) {
    return Math.round(Number(tour.price) * 100) * quantity / 100;
}

export function formatPrice(amount) {
    return currency.format(amount);
}
