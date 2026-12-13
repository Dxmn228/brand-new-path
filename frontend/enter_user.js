const user_window = document.querySelector('.user_window');
const authControls = document.querySelector('#auth_controls');
const accountIcon = document.querySelector('#account_icon');
const adminPanelLink = document.querySelector('#admin-panel-link');
let authCheckVersion = 0;
let accountState = { status: 'checking', account: null };

function getAccountState() {
    return accountState;
}

function publishAccountState(status, account = null) {
    accountState = { status, account };
    document.dispatchEvent(new CustomEvent('account-state', { detail: accountState }));
}

document.querySelectorAll('.enter_user').forEach(button => {
    button.addEventListener('click', open_user_window);
});

user_window?.querySelectorAll('.exit_button').forEach(button => {
    button.addEventListener('click', close_user_window);
});
user_window?.querySelector('[data-organization-registration]')?.addEventListener('click', close_user_window);

function updateAuthUI(isAuthenticated, isAdmin = false) {
    if (authControls) authControls.hidden = isAuthenticated;
    if (accountIcon) accountIcon.hidden = !isAuthenticated;
    if (adminPanelLink) adminPanelLink.hidden = !isAuthenticated || !isAdmin;
    if (isAuthenticated) close_user_window();
}

function open_user_window() {
    if (user_window) {
        user_window.hidden = false;
        user_window.classList.add('active');
    }
}

// Подтверждаем авторизацию на сервере, а не по одному наличию токена.
async function checkAuthentication() {
    const version = ++authCheckVersion;
    const token = sessionStorage.getItem('access_token');
    if (!token) {
        updateAuthUI(false);
        publishAccountState('guest');
        return false;
    }

    try {
        const account = await getCurrentAccount(token);
        // Ответ старой проверки не должен отменять новый успешный вход.
        if (version !== authCheckVersion || sessionStorage.getItem('access_token') !== token) return false;
        updateAuthUI(true, account.role === 'user' && account.is_admin);
        publishAccountState('signed-in', account);
        return true;
    } catch (error) {
        if (version !== authCheckVersion || sessionStorage.getItem('access_token') !== token) return false;
        if (error.status === 401) sessionStorage.removeItem('access_token');
        // При временной ошибке сервера сохраняем токен для повторной проверки.
        updateAuthUI(false);
        publishAccountState(error.status === 401 ? 'guest' : 'unavailable');
        return false;
    }
}

// Вход доступен сразу, проверка сохранённого токена выполняется в фоне.
updateAuthUI(false);
checkAuthentication();
window.addEventListener('focus', checkAuthentication);
window.addEventListener('pageshow', event => { if (event.persisted) checkAuthentication(); });

function close_user_window() {
    if (user_window) {
        user_window.classList.remove('active');
        user_window.hidden = true;
    }
}

const loginForm = document.querySelector("#login-form");
const loginMessage = document.querySelector("#login-message");

if (loginForm && loginMessage) {
    const { account_role: role, identifier, password: loginPassword } = loginForm.elements;

    function updateLoginLengthLimits() {
        const personal = role?.value === "user";
        identifier.minLength = personal ? 11 : 1;
        identifier.maxLength = personal ? 25 : 254;
        loginPassword.maxLength = personal ? 25 : 4096;
        if (personal) {
            identifier.pattern = String.raw`[^@\s]+@[^@\s]+|[+]7[0-9]{10}`;
            identifier.title = "Введите e-mail или телефон в формате +79001234567.";
        } else {
            identifier.removeAttribute("pattern");
            identifier.removeAttribute("title");
        }
    }

    role?.addEventListener("change", updateLoginLengthLimits);
    updateLoginLengthLimits();

    loginForm.addEventListener("input", () => {
        if (loginMessage.dataset.state === "error") {
            loginMessage.textContent = "";
            loginMessage.dataset.state = "";
        }
    });

    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const submitButton = loginForm.querySelector('button[type="submit"]');
        if (submitButton.disabled) return;
        if (!loginForm.reportValidity()) return;

        const emailOrPhone =
            loginForm.elements.identifier.value.trim();

        const password =
            loginForm.elements.password.value;

        loginMessage.dataset.state = "pending";
        loginMessage.textContent = "Выполняется вход...";

        submitButton.disabled = true;

        try {
            const data = await loginUser(emailOrPhone, password, loginForm.elements.account_role?.value);

            // Сохраняем access-токен на время текущей вкладки.
            sessionStorage.setItem(
                "access_token",
                data.access_token
            );

            loginMessage.dataset.state = "success";
            loginMessage.textContent = "Вход выполнен успешно!";

            authCheckVersion++;
            updateAuthUI(true);
            publishAccountState('checking');
            document.dispatchEvent(new Event('account-login'));
            loginForm.elements.password.value = "";
            accountIcon?.querySelector('.account_button')?.focus();
            checkAuthentication();

        } catch (error) {
            loginMessage.dataset.state = "error";
            loginMessage.textContent = error instanceof TypeError
                ? "Не удалось связаться с сервером. Проверьте соединение и попробуйте снова."
                : error.message || "Не удалось выполнить вход";

        } finally {
            submitButton.disabled = false;
        }
    });
}
