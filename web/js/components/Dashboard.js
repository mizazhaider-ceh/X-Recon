/** Start page: counts, a quick scan, and the live output of the scan. */

import { api } from '../api.js';
import { scanClient } from '../scanClient.js';
import { clockTime, el, toast } from '../ui.js';

const QUICK_MODULES = ['port_scanner', 'service_detector', 'dns_scanner'];
const AI_STATES = {
    ready: 'Ready', no_provider: 'Not set up', no_key: 'No key', no_model: 'No model', not_answering: 'Not answering',
};
const SHOWN_LINES = 2000;

export class Dashboard {
    constructor() {
        this.target = '';   // kept while the page is open, never stored
    }

    render(container) {
        this.stats = {};
        const stat = (id, icon, label) => {
            this.stats[id] = el('div', { class: 'stat-value', id: `stat-${id}` }, '--');
            return el('div', { class: 'stat-card' }, el('div', { class: 'stat-icon', 'aria-hidden': 'true' }, icon),
                el('div', { class: 'stat-info' }, this.stats[id], el('div', { class: 'stat-label' }, label)));
        };

        this.targetField = el('input', {
            type: 'text', id: 'quick-target', class: 'form-input', placeholder: 'e.g. scanme.nmap.org', autocomplete: 'off', spellcheck: 'false',
            value: this.target, oninput: event => { this.target = event.target.value; },
            onkeydown: event => { if (event.key === 'Enter') this.launch(); },
        });
        this.modules = el('div', { class: 'quick-modules' });
        this.launchButton = el('button', { class: 'btn btn-primary', id: 'btn-quick-scan', type: 'button', onclick: () => this.launch() }, '☠️ Launch scan');
        this.stopButton = el('button', { class: 'btn btn-danger', id: 'btn-stop-scan', type: 'button', onclick: () => scanClient.stop() }, '⏹️ Stop');
        this.dot = el('span', { class: 'status-dot' });
        this.status = el('span', { id: 'scan-status-text', role: 'status' });
        this.output = el('div', { class: 'scan-output', id: 'terminal-output', role: 'log', 'aria-label': 'Scan output', tabindex: '0' });
        this.progress = el('div', { class: 'scan-progress' });

        container.append(
            el('div', { class: 'page-header' }, el('h2', { class: 'page-title' }, 'COMMAND CENTER')),
            el('div', { class: 'stats-grid' }, stat('reports', '📄', 'Saved reports'), stat('targets', '🎯', 'Targets'), stat('ai', '🤖', 'AI assistant')),
            el('div', { class: 'card', style: 'margin-bottom: var(--space-lg)' },
                el('div', { class: 'card-header' }, el('h3', {}, '⚡ Quick Scan'), el('div', { class: 'scan-status' }, this.dot, this.status)),
                el('div', { class: 'quick-row' },
                    el('div', { class: 'quick-target' }, el('label', { class: 'form-label', for: 'quick-target' }, 'Target'), this.targetField),
                    this.modules, this.launchButton, this.stopButton)),
            el('div', { class: 'card' },
                el('div', { class: 'card-header' }, el('h3', {}, '🖥️ Live Output'),
                    el('button', { class: 'btn btn-secondary btn-sm', type: 'button', onclick: () => this.clear() }, 'Clear')),
                this.output, this.progress));

        this.showModules();
        this.showLines(scanClient.store.lines.slice(-SHOWN_LINES));
        if (!this.output.childElementCount) this.showLines([{ at: Date.now() / 1000, kind: 'info', text: 'Ready. Results of a scan appear here.' }]);
        this.showState();
        this.loadStats();
        this.wasActive = scanClient.store.active;
        this.stopListening = scanClient.listen(change => this.update(change));
    }

    destroy() {
        this.stopListening?.();
    }

    update({ lines, reset }) {
        if (reset) this.output.replaceChildren();
        this.showLines(lines);
        this.showState();
        const { store } = scanClient;
        const { active } = store;
        if (store.moduleName !== this.lastModule || (this.wasActive && !active)) this.loadStats();
        this.lastModule = store.moduleName;
        this.wasActive = active;
    }

    async showModules() {
        try {
            const cards = await api.getModules();
            const quick = cards.filter(card => QUICK_MODULES.includes(card.id));
            this.modules.replaceChildren(...(quick.length ? quick : cards).filter(card => card.available).map(card => el('label', { class: 'quick-scan-option' },
                el('input', { type: 'checkbox', class: 'quick-module', value: card.id, checked: card.selected }), `${card.icon} ${card.name}`)));
        } catch (error) {
            toast(error.message, 'error');
        }
    }

    launch() {
        const target = this.targetField.value.trim();
        const modules = [...this.modules.querySelectorAll('.quick-module:checked')].map(box => box.value);
        if (!target) toast('Enter a target first', 'error');
        else if (!modules.length) toast('Choose at least one module', 'error');
        else scanClient.start({ target, modules });
    }

    clear() {
        scanClient.store.lines.length = 0;
        this.output.replaceChildren();
    }

    showLines(lines) {
        if (!lines.length) return;
        const box = this.output;
        const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 60;   // do not pull away someone who reads back
        box.append(...lines.map(line => el('div', { class: `terminal-line terminal-${line.kind}` },
            el('span', { class: 'terminal-time' }, clockTime(line.at)), el('span', { class: 'terminal-msg' }, line.text))));
        while (box.childElementCount > SHOWN_LINES) box.firstElementChild.remove();
        if (atEnd) box.scrollTop = box.scrollHeight;
    }

    showState() {
        const { store, connection } = scanClient;
        let text = 'Ready';
        if (store.state === 'stopping') text = 'Stopping...';
        else if (store.active) text = `Scanning ${store.target}${store.moduleName ? `: ${store.moduleName}` : ''}`;
        else if (connection !== 'open') text = 'Not connected';
        else if (store.state !== 'idle') text = store.outcome().text;
        if (this.status.textContent !== text) this.status.textContent = text;
        this.dot.className = `status-dot ${store.active ? 'scanning' : connection === 'open' ? 'online' : ''}`;
        this.launchButton.hidden = store.active;
        this.launchButton.disabled = connection !== 'open';
        this.stopButton.hidden = !store.active;
        this.stopButton.disabled = store.state === 'stopping' || connection !== 'open';
        this.progress.textContent = store.progress;
    }

    async loadStats() {
        try {
            const stats = await api.getStats();
            this.stats.reports.textContent = stats.reports;
            this.stats.targets.textContent = stats.targets;
            this.stats.ai.textContent = AI_STATES[stats.ai.state] ?? stats.ai.state;
            this.stats.ai.classList.add('is-word');
        } catch { /* the connection text already says it */ }
    }
}
