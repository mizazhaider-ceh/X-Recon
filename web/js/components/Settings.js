/** Settings: AI provider, scan limits and colours. Keys are never shown here. */

import { api } from '../api.js';
import { THEMES, currentTheme, saveTheme } from '../theme.js';
import { el, toast } from '../ui.js';

export class Settings {
    async render(container) {
        container.append(el('div', { class: 'page-header' }, el('h2', { class: 'page-title' }, 'SETTINGS')));
        let settings;
        try {
            settings = await api.getSettings();
        } catch (error) {
            container.append(el('p', { class: 'empty-note' }, error.message));
            return;
        }
        this.providers = settings.providers;

        this.provider = el('select', { id: 'setting-provider', class: 'form-select', onchange: () => this.providerChanged() },
            el('option', { value: '' }, 'Off'), this.providers.map(provider => el('option', { value: provider.id }, provider.name)));
        this.provider.value = settings.provider;
        this.note = el('p', { class: 'hint', id: 'provider-note' });
        this.model = el('input', {
            type: 'text', id: 'setting-model', class: 'form-input', list: 'model-names', autocomplete: 'off', spellcheck: 'false',
            placeholder: 'Load the list, or type a name', value: settings.model,
        });
        this.names = el('datalist', { id: 'model-names' });
        this.loadButton = el('button', { class: 'btn btn-secondary', id: 'btn-load-models', type: 'button', onclick: () => this.loadModels() }, 'Load models');
        const number = (id, label, value, max, hint) => el('div', { class: 'form-group' }, el('label', { class: 'form-label', for: id }, label),
            el('input', { type: 'number', id, class: 'form-input', min: '1', max: String(max), step: '1', value }), el('p', { class: 'hint' }, hint));

        container.append(
            el('div', { class: 'card settings-block' },
                el('h3', {}, 'AI assistant'),
                el('div', { class: 'form-group' }, el('label', { class: 'form-label', for: 'setting-provider' }, 'Provider'), this.provider, this.note),
                el('div', { class: 'form-group' }, el('label', { class: 'form-label', for: 'setting-model' }, 'Model'),
                    el('div', { class: 'settings-row' }, this.model, this.loadButton), this.names)),
            el('div', { class: 'card settings-block' },
                el('h3', {}, 'Scans'),
                el('div', { class: 'settings-numbers' },
                    number('setting-rate', 'Directory finder: requests a second', settings.directory_rate, 100, 'Follow the limit of the programme. 1 to 100.'),
                    number('setting-minutes', 'Time limit for each module, in minutes', settings.module_minutes, 240, '1 to 240.'))),
            el('button', { class: 'btn btn-primary settings-save', id: 'btn-save-settings', type: 'button', onclick: () => this.save() }, 'Save settings'),
            el('div', { class: 'card settings-block' },
                el('h3', {}, 'Colours'),
                el('label', { class: 'form-label', for: 'setting-theme' }, 'Theme'),
                el('select', { id: 'setting-theme', class: 'form-select', onchange: event => saveTheme(event.target.value) },
                    Object.entries(THEMES).map(([id, name]) => el('option', { value: id, selected: id === currentTheme() }, name)))));
        this.showNote();
    }

    providerChanged() {
        this.model.value = '';
        this.names.replaceChildren();
        this.showNote();
    }

    showNote() {
        const provider = this.providers.find(item => item.id === this.provider.value);
        const parts = provider ? [provider.note] : ['Choose who answers in the AI chat.'];
        if (provider?.key_set) parts.push('Key set.');
        else if (provider && !provider.ready) parts.push(`Not set up yet. Run python setup_ai.py in the terminal, or add ${provider.key_name} to the .env file.`);
        this.note.textContent = parts.join(' ');
        this.loadButton.disabled = !provider;
    }

    async loadModels() {
        this.loadButton.disabled = true;
        try {
            const { models, problem } = await api.getModels(this.provider.value);
            this.names.replaceChildren(...models.map(name => el('option', { value: name })));
            if (problem) toast(problem, 'error');
            else {
                toast(`${models.length} model(s). Click the Model field to choose one.`, 'success');
                this.model.focus();
            }
        } catch (error) {
            toast(error.message, 'error');
        }
        this.loadButton.disabled = false;
    }

    async save() {
        try {
            await api.saveSettings({
                provider: this.provider.value, model: this.model.value.trim(),
                directory_rate: document.getElementById('setting-rate').valueAsNumber,
                module_minutes: document.getElementById('setting-minutes').valueAsNumber,
            });
            toast('Settings saved', 'success');
        } catch (error) {
            toast(error.message, 'error');
        }
    }
}
