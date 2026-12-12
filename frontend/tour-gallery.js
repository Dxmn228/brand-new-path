function button(label, text = '') {
    const control = document.createElement('button');
    control.type = 'button';
    control.setAttribute('aria-label', label);
    control.textContent = text;
    return control;
}

export function createGallery(title, images) {
    const gallery = document.createElement('section');
    gallery.className = 'tour-gallery';
    gallery.setAttribute('aria-label', 'Фотографии экскурсии «' + title + '»');
    const track = document.createElement('div');
    track.className = 'tour-track';
    const previous = button('Предыдущее фото', '‹');
    const next = button('Следующее фото', '›');
    const markers = document.createElement('div');
    markers.className = 'tour-markers';
    const status = document.createElement('span');
    status.setAttribute('role', 'status');
    gallery.append(previous, next, track, markers, status);

    for (const [url, alt] of images) {
        const slide = document.createElement('div');
        const image = document.createElement('img');
        image.alt = alt;
        image.loading = 'lazy';
        image.addEventListener('error', () => {
            slide.remove();
            configure();
        }, { once: true });
        image.src = url;
        slide.append(image);
        track.append(slide);
    }

    const slides = track.children;
    let current;
    let pending;
    let startPosition;
    let active;
    let frame;
    let timer;

    function configure() {
        if (!slides.length) {
            gallery.remove();
            return;
        }
        pending = active = null;
        markers.replaceChildren();
        status.textContent = '';
        const multiple = slides.length > 1;
        previous.hidden = next.hidden = markers.hidden = !multiple;
        track.tabIndex = multiple ? 0 : -1;
        track.style.removeProperty('--current');
        if (!CSS.supports('order: sibling-count()')) {
            track.style.setProperty('--count', slides.length);
        }
        if (multiple) gallery.setAttribute('aria-roledescription', 'карусель');
        else gallery.removeAttribute('aria-roledescription');
        for (const [index, slide] of Array.from(slides).entries()) {
            slide.setAttribute('role', 'group');
            slide.setAttribute('aria-roledescription', 'слайд');
            slide.setAttribute('aria-label', (index + 1) + ' из ' + slides.length);
            const marker = button('Показать фото ' + (index + 1));
            marker.addEventListener('click', () => goTo(slide, true));
            markers.append(marker);
        }
        current = slides[0];
        highlight(current);
        requestAnimationFrame(() => {
            if (!track.isConnected || !slides.length) return;
            current = nearest();
            settle();
        });
    }

    function distance(slide) {
        return slide.getBoundingClientRect().left - track.getBoundingClientRect().left;
    }

    function nearest() {
        return Array.from(slides).reduce((best, slide) =>
            Math.abs(distance(slide)) < Math.abs(distance(best)) ? slide : best);
    }

    function highlight(slide) {
        if (active === slide) return;
        active = slide;
        markers.querySelector('[aria-current]')?.removeAttribute('aria-current');
        markers.children[Array.from(slides).indexOf(slide)].setAttribute('aria-current', 'true');
    }

    // Move only the end slides visually, preserving the visible photo and DOM order.
    function park(slide, position) {
        if (slides.length < 3 || track.style.getPropertyValue('--current') === position) return;
        const before = distance(slide);
        track.style.scrollSnapType = 'none';
        track.style.overflowX = position ? 'hidden' : '';
        track.style.setProperty('--current', position);
        track.scrollBy({ left: distance(slide) - before, behavior: 'instant' });
        track.style.scrollSnapType = '';
        requestAnimationFrame(() => requestAnimationFrame(() => { track.style.overflowX = ''; }));
    }

    function settle() {
        if (!slides.length) return;
        const slide = nearest();
        // A compensating scroll can finish just as a new smooth scroll starts.
        if (pending && pending !== slide &&
            (track.scrollLeft === startPosition || Math.abs(distance(slide)) > 1)) return;
        pending = null;
        const index = Array.from(slides).indexOf(slide);
        highlight(slide);
        if (slide !== current) status.textContent = 'Фото ' + (index + 1) + ' из ' + slides.length;
        current = slide;
        park(slide, String(index));
        const focused = document.activeElement;
        previous.disabled = slides.length === 2 && index === 0;
        next.disabled = slides.length === 2 && index === 1;
        if (focused === previous && previous.disabled) next.focus({ preventScroll: true });
        if (focused === next && next.disabled) previous.focus({ preventScroll: true });
    }

    function goTo(target, direct = false) {
        if (!target || target === pending) return;
        const visible = nearest();
        if (direct && visible !== target) park(visible, '');
        pending = target;
        startPosition = track.scrollLeft;
        highlight(target);
        const left = distance(target);
        track.scrollBy({ left });
        if (Math.abs(left) < 1) settle();
    }

    function step(direction) {
        const index = Array.from(slides).indexOf(pending ?? nearest());
        const target = index + direction;
        if (slides.length === 2 && !slides[target]) return;
        goTo(slides[(target + slides.length) % slides.length]);
    }

    previous.addEventListener('click', () => step(-1));
    next.addEventListener('click', () => step(1));
    for (const event of ['pointerdown', 'keydown', 'wheel']) {
        track.addEventListener(event, () => { pending = null; }, { passive: true });
    }
    const hasScrollEnd = 'onscrollend' in track;
    if (hasScrollEnd) track.addEventListener('scrollend', settle);
    track.addEventListener('scroll', () => {
        if (!pending && !frame) {
            frame = requestAnimationFrame(() => {
                frame = null;
                if (!pending && slides.length) highlight(nearest());
            });
        }
        if (!hasScrollEnd) {
            clearTimeout(timer);
            timer = setTimeout(settle, 140);
        }
    });
    configure();
    return gallery;
}
