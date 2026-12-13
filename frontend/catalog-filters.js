import { getCatalogData } from './catalog-data.js';

async function loadThemes(select, theme, status) {
    try {
        const themes = await getCatalogData('/themes');
        for (const item of themes) select.add(new Option(item.name, item.slug));
        if (themes.some(item => item.slug === theme)) select.value = theme;
        select.disabled = !themes.length;
        if (!themes.length) status.textContent = 'Тематики ещё не добавлены.';
    } catch {
        status.textContent = 'Не удалось загрузить тематики.';
    }
}

export function configureCatalogFilters(section, query) {
    const form = section.querySelector('form');
    const params = new URLSearchParams();
    for (const field of form.elements) {
        if (!field.name) continue;
        const value = query.get(field.name);
        if (!value) continue;
        if (field.name === 'sort_by' && !Array.from(field.options).some(option => option.value === value)) continue;
        params.set(field.name, value);
        if (field.name !== 'theme_slugs') field.value = value;
    }
    loadThemes(form.elements.theme_slugs, params.get('theme_slugs'), section.querySelector('#catalog-themes-status'));

    const ranges = [
        [form.elements.date_from, form.elements.date_to, 'Дата окончания должна быть не раньше даты начала.'],
        [form.elements.price_min, form.elements.price_max, 'Цена «до» должна быть не меньше цены «от».'],
        [form.elements.duration_min, form.elements.duration_max, 'Продолжительность «до» должна быть не меньше продолжительности «от».'],
    ];
    for (const [lower, upper] of ranges) {
        lower.addEventListener('input', () => upper.setCustomValidity(''));
        upper.addEventListener('input', () => upper.setCustomValidity(''));
    }
    form.addEventListener('submit', event => {
        event.preventDefault();
        for (const [lower, upper, error] of ranges) {
            upper.setCustomValidity(lower.valueAsNumber > upper.valueAsNumber ? error : '');
        }
        if (!form.reportValidity()) return;

        const selected = new URLSearchParams();
        for (const [field, value] of new FormData(form)) {
            if (value) selected.append(field, value);
        }
        const target = new URL(form.action);
        target.search = selected.toString();
        location.assign(target.href);
    });
    section.hidden = false;
    return params;
}
