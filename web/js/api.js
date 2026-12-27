/** Requests to the X-Recon server. */

export class ApiError extends Error {
    constructor(message, status) {
        super(message);
        this.status = status;
    }
}

async function request(path, options = {}) {
    let answer;
    try {
        answer = await fetch(path, options);
    } catch {
        throw new ApiError('X-Recon does not answer. Is it still running?', 0);
    }
    const body = await answer.json().catch(() => ({}));
    if (!answer.ok) throw new ApiError(body.detail || `Error ${answer.status}`, answer.status);
    return body;
}

export const api = {
    getStatus: () => request('/api/status'),
    getStats: () => request('/api/stats'),
    getModules: () => request('/api/modules'),
    getReports: () => request('/api/reports'),
    deleteReport: name => request(`/api/reports/${encodeURIComponent(name)}`, { method: 'DELETE' }),
    getSettings: () => request('/api/settings'),
    saveSettings: changes => request('/api/settings', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(changes),
    }),
    getModels: provider => request(`/api/ai/models?provider=${encodeURIComponent(provider)}`),
};

/**
 * A socket that connects again by itself.
 * handlers: onMessage(object), onChange('open' | 'closed' | 'locked')
 */
export class LiveSocket {
    constructor(path, handlers) {
        this.path = path;
        this.handlers = handlers;
        this.tries = 0;
        this.closed = false;
        this._connect();
    }

    get open() {
        return this.socket.readyState === WebSocket.OPEN;
    }

    send(message) {
        if (!this.open) return false;
        this.socket.send(JSON.stringify(message));
        return true;
    }

    close() {
        this.closed = true;
        clearTimeout(this.timer);
        this.socket.close();
    }

    _connect() {
        this.socket = new WebSocket(`ws://${window.location.host}${this.path}`);
        this.socket.onopen = () => {
            this.tries = 0;
            this.handlers.onChange?.('open');
        };
        this.socket.onmessage = event => this.handlers.onMessage(JSON.parse(event.data));
        this.socket.onclose = () => this._again();
    }

    async _again() {
        if (this.closed) return;
        this.handlers.onChange?.('closed');
        // After a restart the server no longer knows this page. Trying again would never help.
        const locked = await api.getStatus().then(() => false, error => error.status === 403);
        if (this.closed) return;
        if (locked) {
            this.handlers.onChange?.('locked');
            return;
        }
        this.tries += 1;
        this.timer = setTimeout(() => this._connect(), Math.min(10_000, 500 * 2 ** this.tries));
    }
}
