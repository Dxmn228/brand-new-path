const storageKey = 'brand-new-path.cart.v1';

export function readCart() {
    const cart = {};
    let saved;
    try {
        saved = JSON.parse(sessionStorage.getItem(storageKey));
    } catch {
        return cart;
    }

    for (const [id, count] of Object.entries(saved ?? {})) {
        if (/^(?:[1-9]\d*|[a-z][a-z0-9]*(?:-[a-z0-9]+)+)$/.test(id)
            && Number.isSafeInteger(count) && count > 0 && count <= 99) {
            cart[id] = count;
        }
    }
    return cart;
}

export function writeCart(cart) {
    try {
        sessionStorage.setItem(storageKey, JSON.stringify(cart));
        return true;
    } catch {
        return false;
    }
}
