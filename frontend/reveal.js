{
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const blocks = document.querySelectorAll('[data-reveal]');

    if (blocks.length && !reducedMotion.matches) {
        const source = 'https://unpkg.com/aos@2.3.4/dist/';
        const stylesheet = document.createElement('link');
        stylesheet.rel = 'stylesheet';
        stylesheet.href = source + 'aos.css';

        const script = document.createElement('script');
        script.src = source + 'aos.js';
        script.async = true;

        function load(resource) {
            return new Promise((resolve, reject) => {
                resource.addEventListener('load', resolve, { once: true });
                resource.addEventListener('error', reject, { once: true });
                document.head.append(resource);
            });
        }

        Promise.all([load(stylesheet), load(script)]).then(() => {
            if (reducedMotion.matches || !window.AOS) return;

            for (const block of blocks) {
                block.dataset.aos = block.dataset.reveal || 'fade-up';
            }

            window.AOS.init({ once: true, offset: 32, duration: 650, easing: 'ease-out-cubic' });
        }).catch(() => {
            for (const block of blocks) {
                block.removeAttribute('data-aos');
            }
        });
    }
}
