/** The list of saved reports. */

import { api } from '../api.js';
import { ask, el, toast } from '../ui.js';

const ICONS = { html: '🌐', json: '📊', txt: '📄' };

function size(bytes) {
    return bytes < 1024 ? `${bytes} bytes` : `${(bytes / 1024).toFixed(bytes < 10240 ? 1 : 0)} KB`;
}

export class Reports {
    render(container) {
        this.reports = [];
        this.search = el('input', {
            type: 'text', id: 'report-search', class: 'form-input', placeholder: 'Search reports...', 'aria-label': 'Search reports', oninput: () => this.show(),
        });
        this.list = el('div', { class: 'reports-grid' });
        container.append(
            el('div', { class: 'page-header' }, el('h2', { class: 'page-title' }, 'REPORTS')),
            el('div', { class: 'card' },
                el('div', { class: 'card-header' }, el('div', { class: 'reports-tools' }, this.search,
                    el('div', { class: 'settings-row' },
                        el('button', { class: 'btn btn-secondary btn-sm', id: 'btn-refresh', type: 'button', onclick: () => this.load() }, '🔄 Refresh'),
                        el('button', { class: 'btn btn-danger btn-sm', id: 'btn-clear-all', type: 'button', onclick: () => this.removeAll() }, '🗑️ Delete shown')))),
                this.list));
        this.load();
    }

    async load() {
        try {
            this.reports = await api.getReports();
            this.show();
        } catch (error) {
            this.list.replaceChildren(el('p', { class: 'empty-note' }, error.message));
        }
    }

    shown() {
        const words = this.search.value.toLowerCase();
        return this.reports.filter(report => report.name.toLowerCase().includes(words));
    }

    show() {
        const reports = this.shown();
        if (!reports.length) {
            this.list.replaceChildren(el('p', { class: 'empty-note' }, this.reports.length ? 'No report has this in its name.' : 'No reports yet. Run a scan to make one.'));
            return;
        }
        this.list.replaceChildren(...reports.map(report => el('div', { class: 'report-card' },
            el('div', { class: 'report-icon', 'aria-hidden': 'true' }, ICONS[report.name.split('.').pop()] ?? '📄'),
            el('div', { class: 'report-name' }, report.name),
            el('div', { class: 'report-meta' }, el('span', {}, size(report.size)), el('span', {}, new Date(report.modified * 1000).toLocaleString())),
            el('div', { class: 'report-actions' },
                el('a', { class: 'btn btn-primary btn-sm', href: `/reports/${encodeURIComponent(report.name)}`, target: '_blank', rel: 'noopener' }, '📖 Open'),
                el('button', { class: 'btn btn-danger btn-sm', type: 'button', onclick: () => this.remove([report]) }, '🗑️ Delete')))));
    }

    removeAll() {
        const reports = this.shown();
        if (reports.length) this.remove(reports);
    }

    async remove(reports) {
        const one = reports.length === 1;
        const sure = await ask({
            title: one ? `Delete ${reports[0].name}?` : `Delete ${reports.length} reports?`, text: 'This cannot be undone.', yes: 'Delete', danger: true,
        });
        if (!sure) return;
        try {
            for (const report of reports) await api.deleteReport(report.name);
            toast(one ? 'Report deleted' : `${reports.length} reports deleted`, 'success');
        } catch (error) {
            toast(error.message, 'error');
        }
        await this.load();
    }
}
