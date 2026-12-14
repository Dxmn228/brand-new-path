import { assetUrl, excursionLink, getCatalogData, getExcursions } from './catalog-data.js';

const list = document.querySelector('#database-guides');
const status = document.querySelector('#guides-status');

function renderGuide(guide, tours) {
    const card = document.createElement('article');
    card.className = 'guide-card';
    card.dataset.reveal = '';
    const source = assetUrl(guide.photo_url);
    if (source) {
        const portrait = document.createElement('img');
        portrait.className = 'guide-portrait';
        portrait.src = source;
        portrait.width = 167;
        portrait.height = 191;
        portrait.alt = '';
        portrait.loading = 'lazy';
        portrait.addEventListener('error', () => portrait.remove(), { once: true });
        card.append(portrait);
    }

    const info = document.createElement('div');
    info.className = 'guide-info';
    const name = document.createElement('h2');
    name.textContent = guide.full_name;
    info.append(name);

    if (guide.experience_years !== null) {
        const experience = document.createElement('p');
        experience.textContent = 'Стаж, лет: ' + guide.experience_years;
        info.append(experience);
    }
    if (guide.bio) {
        const bio = document.createElement('p');
        bio.textContent = guide.bio;
        info.append(bio);
    }
    for (const tour of tours) {
        if (tour.guide.id !== guide.id) continue;
        const heading = document.createElement('h3');
        const link = document.createElement('a');
        link.href = excursionLink(tour.id);
        link.textContent = tour.title;
        heading.append(link);
        info.append(heading);
    }
    card.append(info);
    return card;
}

async function loadGuides() {
    status.textContent = 'Загружаем гидов…';
    try {
        const guides = await getCatalogData('/guides');
        if (!guides.length) {
            status.textContent = 'Опубликованных гидов пока нет.';
            return;
        }
        const tours = [];
        let page = 1;
        try {
            let result;
            do {
                result = await getExcursions(new URLSearchParams({ page, page_size: 100 }));
                tours.push(...result.items);
                page += 1;
            } while (page <= result.pages);
            status.textContent = '';
        } catch {
            status.textContent = 'Список экскурсий гидов не загрузился.';
        }
        list.replaceChildren(...guides.map(guide => renderGuide(guide, tours)));
    } catch (error) {
        status.textContent = error.message;
    }
}

loadGuides();
