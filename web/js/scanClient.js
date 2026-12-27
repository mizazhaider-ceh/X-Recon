/** One connection for the scan, shared by all pages and open the whole time. */

import { LiveSocket } from './api.js';
import { ScanStore } from './scanStore.js';
import { ask, toast } from './ui.js';

class ScanClient {
    constructor() {
        this.store = new ScanStore();
        this.connection = 'closed';
        this.listeners = new Set();
        this.request = null;   // the last scan that was asked for
    }

    connect() {
        this.socket = new LiveSocket('/ws/scan', {
            onMessage: message => this._receive(message),
            onChange: state => {
                this.connection = state;
                this._tell({ connection: true });
            },
        });
    }

    /** `listener({ lines, reset, connection })` is called after each change. Returns a function that ends it. */
    listen(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }

    /** Ask for a scan. The server decides, and answers with events or a refusal. */
    start({ target = '', modules, software = '' }) {
        this.request = { type: 'start_scan', target, modules, software, confirmed: false };
        if (!this.socket.send(this.request)) toast('Not connected to X-Recon. Wait a moment and try again.', 'error');
    }

    stop() {
        this.socket.send({ type: 'stop_scan', scan: this.store.scan });
    }

    async _receive(message) {
        if (message.type === 'refused') {
            await this._refused(message);
            return;
        }
        const before = { run: this.store.run, scan: this.store.scan, state: this.store.state };
        const lines = this.store.apply(message);
        if (message.type === 'hello') this.socket.send(this.store.catchUp());
        this._tell({ lines, reset: before.run !== this.store.run });
        if (message.type === 'state' && message.state === 'running' && this.request && window.location.hash === '#scanner') {
            this.request = null;
            window.location.hash = '#dashboard';
        }
    }

    async _refused({ code, reason }) {
        if (code !== 'needs_permission') {
            toast(reason, 'error');
            return;
        }
        const request = this.request;
        const allowed = await ask({
            title: reason,
            text: ['X-Recon does not know the rules of this target. Check the programme page first: what is in scope, whether scanners are '
                + 'allowed, and how fast you may go.',
            'You are responsible for every scan that you start.'],
            yes: 'Yes, start the scan',
        });
        if (allowed && request) this.socket.send({ ...request, confirmed: true });
    }

    _tell(change) {
        this.listeners.forEach(listener => listener({ lines: [], reset: false, connection: false, ...change }));
    }
}

export const scanClient = new ScanClient();
