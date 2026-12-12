export async function adminRequest(path, { method = 'GET', body, signal } = {}) {
    const token = sessionStorage.getItem('access_token');
    const headers = { Authorization: 'Bearer ' + token };
    const multipart = body instanceof FormData;
    if (body !== undefined && !multipart) headers['Content-Type'] = 'application/json';

    const response = await fetch('/admin/' + path, {
        method, headers, signal, cache: 'no-store',
        body: multipart ? body : JSON.stringify(body),
    });
    if (response.status === 204) return null;
    if (response.ok && response.headers.get('Content-Type')?.startsWith('image/')) return response.blob();

    const data = await response.json().catch(() => null);
    if (response.ok && data !== null) return data;

    const detail = data?.detail;
    const message = response.status === 401 ? 'Сессия истекла. Войди в панель снова.'
        : response.status === 403 ? 'Для этого действия нужны права администратора.'
        : typeof detail === 'string' ? detail
        : Array.isArray(detail) ? detail.map(item => item.msg).join('. ')
        : 'Не удалось получить ответ от сервера.';
    throw new Error(message);
}
