{
    const content = document.querySelector('main');
    const motionAllowed = window.matchMedia('(prefers-reduced-motion: no-preference)');

    if (content && 'IntersectionObserver' in window) {
        const pending = '[data-reveal]:not([data-reveal-seen])';
        const observer = new IntersectionObserver(entries => {
            for (const { target, isIntersecting, intersectionRect } of entries) {
                if (!isIntersecting || !intersectionRect.height || !intersectionRect.width) continue;

                target.setAttribute('data-reveal-seen', '');
                if (motionAllowed.matches && !target.matches(':focus-within')) {
                    target.classList.add('reveal-enter');
                }
                observer.unobserve(target);
            }
        });

        function visitBlocks(root, visit) {
            if (!(root instanceof Element)) return;
            if (root.matches(pending)) visit(root);
            root.querySelectorAll(pending).forEach(visit);
        }

        visitBlocks(content, block => observer.observe(block));
        new MutationObserver(records => {
            for (const record of records) {
                for (const node of record.removedNodes) {
                    if (!content.contains(node)) visitBlocks(node, block => observer.unobserve(block));
                }
                for (const node of record.addedNodes) {
                    if (content.contains(node)) visitBlocks(node, block => observer.observe(block));
                }
            }
        }).observe(content, { childList: true, subtree: true });

        content.addEventListener('focusin', event => {
            event.target.closest('.reveal-enter')?.classList.remove('reveal-enter');
        });

        function clearAnimation(event) {
            if (event.animationName === 'reveal-enter') event.target.classList.remove('reveal-enter');
        }

        content.addEventListener('animationend', clearAnimation);
        content.addEventListener('animationcancel', clearAnimation);
    }
}
