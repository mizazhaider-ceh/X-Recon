/** Choose a target and the modules to run. */

import { api } from '../api.js';
import { scanClient } from '../scanClient.js';
import { el, toast } from '../ui.js';

export class Scanner {
    constructor() {
        this.target = '';
        this.software = '';
        this.cards = [];
    }

    render(container) {
        this.targetField = el('input', {
            type: 'text', id: 'scan-target', class: 'form-input', placeholder: 'e.g. scanme.nmap.org', autocomplete: 'off', spellcheck: 'false',
            'aria-describedby': 'target-hint', value: this.target, oninput: event => { this.target = event.target.value; },
            onkeydown: event => { if (event.key === 'Enter') this.launch(); },
        });
        this.softwareField = el('input', {
            type: 'text', id: 'scan-software', class: 'form-input', placeholder: 'e.g. openssh 7.2, nginx 1.18', autocomplete: 'off', spellcheck: 'false',
            value: this.software, oninput: event => { this.software = event.target.value; },
        });
        this.softwareGroup = el('div', { class: 'form-group', id: 'software-group', hidden: true },
            el('label', { class: 'form-label', for: 'scan-software' }, 'Software to look up'), this.softwareField,
            el('p', { class: 'hint' }, 'The CVE lookup searches these names. It does not read the results of other modules.'));
        this.grid = el('div', { class: 'module-grid', role: 'group', 'aria-label': 'Modules', onchange: () => this.showSoftware() });

        container.append(
            el('div', { class: 'page-header' }, el('h2', { class: 'page-title' }, 'START SCAN')),
            el('div', { class: 'card' },
                el('h3', { style: 'margin-bottom: var(--space-lg)' }, 'New Scan'),
                el('p', { class: 'notice' }, 'X-Recon does not know the rules of a bug bounty programme. Read them before you scan. The '
                    + 'directory finder keeps to the speed on the Settings page, but the port scan opens many connections at once.'),
                el('div', { class: 'form-group' },
                    el('label', { class: 'form-label', for: 'scan-target' }, 'Target domain or IP address'), this.targetField,
                    el('p', { class: 'hint', id: 'target-hint' }, 'A port or https:// is only used by the directory finder.')),
                el('div', { class: 'form-group' }, el('div', { class: 'form-label' }, 'Modules'), this.grid),
                this.softwareGroup,
                el('button', { class: 'btn btn-primary wide', id: 'btn-launch-scan', type: 'button', onclick: () => this.launch() }, '☠️ Start scan')));
        this.load();
    }

    async load() {
        try {
            this.cards = await api.getModules();
        } catch (error) {
            toast(error.message, 'error');
            return;
        }
        this.grid.replaceChildren(...this.cards.map(card => el('label', { class: `module-option ${card.available ? '' : 'unavailable'}` },
            el('input', { type: 'checkbox', class: 'module-checkbox', value: card.id, checked: card.selected && card.available, disabled: !card.available }),
            el('span', { class: 'module-name' }, `${card.icon} ${card.name}`),
            el('span', { class: 'module-desc' }, card.description),
            card.missing && el('span', { class: 'module-missing' }, card.missing))));
        this.showSoftware();
    }

    chosen() {
        const names = new Set([...this.grid.querySelectorAll('.module-checkbox:checked')].map(box => box.value));
        return this.cards.filter(card => names.has(card.id));
    }

    showSoftware() {
        this.softwareGroup.hidden = !this.chosen().some(card => card.input === 'software');
    }

    launch() {
        const cards = this.chosen();
        const target = this.targetField.value.trim();
        const software = this.softwareGroup.hidden ? '' : this.softwareField.value.trim();
        if (!cards.length) toast('Choose at least one module', 'error');
        else if (!target && cards.some(card => card.input !== 'software')) toast('Enter a target first', 'error');
        else if (!software && cards.some(card => card.input === 'software')) toast('Enter the software to look up', 'error');
        else scanClient.start({ target, modules: cards.map(card => card.id), software });
    }
}
