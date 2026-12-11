let cartAccount;

export function setCartAccount(account) {
    cartAccount = account;
}

function currentStorageKey() {
    if (cartAccount?.id == null || sessionStorage.getItem('access_token') !== cartAccount.token) return null;
    return 'brand-new-path.cart.v2.' + cartAccount.id;
}

export function readCart() {
    const cart = {};
    let saved;
    try {
        const key = currentStorageKey();
        if (!key) return cart;
        saved = JSON.parse(sessionStorage.getItem(key));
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
        const key = currentStorageKey();
        if (!key) return false;
        sessionStorage.setItem(key, JSON.stringify(cart));
        return true;
    } catch {
        return false;
    }
}
