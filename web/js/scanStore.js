/**
 * What the page knows about the scan. It only repeats what the server said:
 * nothing here guesses from words in the output.
 */

const KEPT_LINES = 5000;
const ACTIVE = new Set(['running', 'stopping']);
const IDLE = { state: 'idle', scan: 0, target: '', modules: [], reason: '', results: {} };
const ENDINGS = { done: ['success', 'finished'], failed: ['error', 'failed'], stopped: ['warning', 'stopped'], 'timed out': ['error', 'took too long'] };

export class ScanStore {
    constructor() {
        this.run = null;       // changes when the server restarts
        this.last = 0;         // number of the last event seen
        this.lines = [];
        this.progress = '';
        this.moduleName = '';
        Object.assign(this, IDLE);
    }

    get active() {
        return ACTIVE.has(this.state);
    }

    /** What to ask the server for after a (new) connection. */
    catchUp() {
        return { type: 'catch_up', run: this.run, after: this.last };
    }

    /** Take in one message. Returns the new lines for the output. */
    apply(message) {
        if (typeof message !== 'object' || message === null) return [];
        if (message.type === 'hello') {
            if (message.run !== this.run) {
                this.run = message.run;
                this.last = 0;
                this.lines = [];
                this._setState(message.state);
            }
            return [];
        }
        if (message.type === 'progress') {
            this.progress = message.text;
            return [];
        }
        if (message.type === 'gap') {
            return this._add(null, 'warning', `${message.missed} older line(s) are no longer kept.`);
        }
        if (!(message.n > this.last)) return [];
        this.last = message.n;
        switch (message.type) {
            case 'state': return this._state(message);
            case 'module': return this._module(message);
            case 'output': return this._add(message.at, message.stream === 'error' ? 'error' : 'normal', message.text);
            default: return [];
        }
    }

    /** How the last scan ended, in words. */
    outcome() {
        const results = Object.values(this.results);
        const failed = results.filter(result => result !== 'done').length;
        if (this.reason) return { kind: 'error', text: this.reason };
        if (this.state === 'stopped') return { kind: 'warning', text: 'Stopped. Results so far are kept.' };
        if (failed) return { kind: 'warning', text: `Finished: ${failed} of ${results.length} module(s) did not succeed` };
        return { kind: 'success', text: 'Finished' };
    }

    _setState(message) {
        Object.assign(this, IDLE, {
            state: message.state, scan: message.scan, target: message.target ?? '', modules: message.modules ?? [],
            reason: message.reason ?? '', results: message.results ?? {},
        });
        if (!this.active) {
            this.progress = '';
            this.moduleName = '';
        }
    }

    _state(message) {
        this._setState(message);
        if (message.state === 'running') return this._add(message.at, 'info', `Scan ${message.scan} started${message.target ? `: ${message.target}` : ''}`);
        if (message.state === 'stopping') return this._add(message.at, 'warning', 'Stopping...');
        const { kind, text } = this.outcome();
        return this._add(message.at, kind, text);
    }

    _module(message) {
        this.progress = '';
        this.moduleName = message.name;
        if (message.result === 'started') return this._add(message.at, 'info', `${message.name}: started`);
        const [kind, word] = ENDINGS[message.result] ?? ['warning', message.result];
        return this._add(message.at, kind, `${message.name}: ${word} (${message.seconds} s)`);
    }

    _add(at, kind, text) {
        const line = { at: at ?? Date.now() / 1000, kind, text };
        this.lines.push(line);
        if (this.lines.length > KEPT_LINES) this.lines.shift();
        return [line];
    }
}
