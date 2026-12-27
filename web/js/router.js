/** Shows the page that belongs to the part of the address after #. */

class Router {
    constructor() {
        this.routes = new Map();
        this.current = null;
        this.container = null;
    }

    register(name, component) {
        this.routes.set(name, component);
    }

    start(container) {
        this.container = container;
        window.addEventListener('hashchange', () => this.show());
        this.show();
    }

    show() {
        const name = window.location.hash.slice(1) || 'dashboard';
        const component = this.routes.get(name);
        if (!component) {
            window.location.hash = 'dashboard';
            return;
        }
        document.querySelectorAll('.nav-link').forEach(link => {
            const active = link.dataset.route === name;
            link.classList.toggle('active', active);
            if (active) link.setAttribute('aria-current', 'page');
            else link.removeAttribute('aria-current');
        });
        this.current?.destroy?.();
        this.current = component;
        this.container.replaceChildren();
        this.container.scrollTop = 0;
        component.render(this.container);
    }
}

export const router = new Router();
