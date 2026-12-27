/** The AI chat. The conversation lives on the server, not in the browser. */

import { LiveSocket } from '../api.js';
import { formatAnswer } from '../format.js';
import { ask, el, toast } from '../ui.js';

const QUESTIONS = {
    '🔍 Port scanning': 'How do I scan ports with nmap?',
    '💉 SQL injection': 'Explain SQL injection and how to test for it with permission',
    '🌐 Subdomains': 'How do I find subdomains of a target in scope?',
    '📝 Bug report': 'What belongs in a good bug bounty report?',
};
const NOT_READY = {
    no_provider: 'Choose an AI provider on the Settings page.', no_key: 'The provider has no key yet. Run python setup_ai.py.',
    no_model: 'Choose a model on the Settings page.',
};

export class AIChat {
    render(container) {
        this.messages = [];
        this.busy = false;
        this.badge = el('span', { id: 'connection-badge', class: 'connection-badge offline' }, 'Connecting...');
        this.privacy = el('div', { class: 'chat-privacy', role: 'note' });
        this.body = el('div', { id: 'chat-messages', class: 'chat-body', role: 'log', 'aria-label': 'Conversation' });
        this.waiting = el('div', { class: 'typing-bar', hidden: true }, '🤖 X-AI is thinking...');
        this.field = el('input', {
            type: 'text', id: 'chat-input', placeholder: 'Ask about security, commands, vulnerabilities...', 'aria-label': 'Your question', autocomplete: 'off',
            onkeydown: event => { if (event.key === 'Enter') this.send(); },
        });
        this.sendButton = el('button', { id: 'btn-send', class: 'btn-send', type: 'button', title: 'Send', 'aria-label': 'Send', onclick: () => this.send() }, '➤');
        this.stopButton = el('button', { id: 'btn-cancel', class: 'btn-send', type: 'button', title: 'Stop the answer', 'aria-label': 'Stop the answer', hidden: true,
            onclick: () => this.socket.send({ type: 'cancel' }) }, '⏹');

        container.append(el('div', { class: 'ai-chat-simple' },
            el('div', { class: 'chat-header-bar' },
                el('div', { class: 'chat-title' }, el('span', { class: 'chat-icon' }, '🤖'), el('span', {}, 'X-AI Assistant'), this.badge),
                el('div', { class: 'chat-options' },
                    el('button', { class: 'btn-option', type: 'button', title: 'Save the chat as a file', 'aria-label': 'Save the chat as a file', onclick: () => this.save() }, '📥'),
                    el('button', { class: 'btn-option btn-danger', type: 'button', title: 'Clear the chat', 'aria-label': 'Clear the chat', onclick: () => this.clear() }, '🗑️'))),
            this.privacy, this.body, this.waiting,
            el('div', { class: 'chat-footer' }, this.field, this.sendButton, this.stopButton)));
        this.socket = new LiveSocket('/ws/ai', {
            onMessage: message => this.receive(message),
            onChange: state => { if (state !== 'open') this.showBadge(false, 'Offline'); },
        });
    }

    destroy() {
        this.socket?.close();
        cancelAnimationFrame(this.frame);
    }

    receive(message) {
        switch (message.type) {
            case 'history':
                this.messages = message.messages;
                this.showStatus(message.status);
                this.showAll();
                this.setBusy(message.busy);
                break;
            case 'question':
                this.messages.push({ role: 'user', text: message.text });
                this.add(this.messages.at(-1));
                this.setBusy(true);
                break;
            case 'delta':
                if (this.messages.at(-1)?.role !== 'ai') {
                    this.messages.push({ role: 'ai', text: '' });
                    this.add(this.messages.at(-1));
                }
                this.messages.at(-1).text += message.text;
                // Many small pieces can arrive between two pictures on the screen
                this.frame ??= requestAnimationFrame(() => this.showLast());
                break;
            case 'done':
                if (message.message) {
                    if (this.messages.at(-1)?.role !== 'ai') {
                        this.messages.push({ role: 'ai', text: '' });
                        this.add(this.messages.at(-1));
                    }
                    this.messages.at(-1).note = message.message;
                }
                this.showLast();
                this.showStatus(message.status);
                this.setBusy(false);
                break;
            default:
        }
    }

    send(text = this.field.value.trim()) {
        if (!text || this.busy) return;
        if (this.socket.send({ type: 'ask', text })) this.field.value = '';
        else toast('Not connected to X-Recon. Wait a moment and try again.', 'error');
    }

    async clear() {
        if (this.messages.length && await ask({ title: 'Clear this chat?', text: 'This cannot be undone.', yes: 'Clear', danger: true })) {
            this.socket.send({ type: 'clear' });
        }
    }

    save() {
        if (!this.messages.length) return;
        const text = this.messages.map(message => `[${message.role === 'user' ? 'You' : 'X-AI'}]\n${message.text || message.note || ''}\n`).join('\n');
        const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
        el('a', { href: url, download: 'xrecon-chat.txt' }).click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    setBusy(busy) {
        this.busy = busy;
        this.waiting.hidden = !busy;
        this.sendButton.hidden = busy;
        this.stopButton.hidden = !busy;
    }

    showBadge(good, text) {
        this.badge.className = `connection-badge ${good ? 'online' : 'offline'}`;
        this.badge.textContent = text;
    }

    showStatus(status) {
        const help = NOT_READY[status.state];
        this.showBadge(status.state === 'ready', { ready: 'Ready', not_answering: 'Not answering' }[status.state] ?? 'Not set up');
        let text = help;
        if (!help && status.local) text = `${status.model} answers on this computer. Nothing leaves it.`;
        else if (!help) text = `${status.provider} answers with ${status.model}. It receives everything that you type or paste here.`;
        this.privacy.textContent = `${text} X-AI cannot see your scans or reports.`;
    }

    showAll() {
        this.body.replaceChildren();
        if (!this.messages.length) {
            this.body.append(el('div', { class: 'welcome-msg' }, el('div', { class: 'welcome-icon' }, '🤖'),
                el('h3', {}, "Hi! I'm ", el('span', { class: 'hl-name' }, 'X-AI')),
                el('p', {}, 'Your security assistant by ', el('span', { class: 'hl-creator' }, 'Muhammad Izaz Haider')),
                el('div', { class: 'quick-asks' }, Object.entries(QUESTIONS).map(([label, question]) =>
                    el('button', { class: 'quick-btn', type: 'button', onclick: () => this.send(question) }, label)))));
        }
        this.messages.forEach(message => this.add(message));
    }

    add(message) {
        this.body.querySelector('.welcome-msg')?.remove();
        const mine = message.role === 'user';
        const bubble = el('div', { class: 'msg-bubble' });
        this.body.append(el('div', { class: `msg ${mine ? 'msg-user' : 'msg-ai'}` }, el('div', { class: 'msg-avatar', 'aria-hidden': 'true' }, mine ? '👤' : '🤖'),
            el('div', { class: 'msg-content' }, bubble)));
        this.fill(bubble, message);
        this.body.scrollTop = this.body.scrollHeight;
    }

    fill(bubble, message) {
        if (message.role === 'user') bubble.textContent = message.text;
        else bubble.innerHTML = formatAnswer(message.text);   // escapes everything: see format.js
        bubble.hidden = !message.text;
        bubble.parentElement.querySelector('.msg-note')?.remove();
        if (message.note) bubble.after(el('div', { class: 'msg-note' }, message.note));
    }

    showLast() {
        cancelAnimationFrame(this.frame);
        this.frame = undefined;
        const bubble = this.body.querySelector('.msg:last-child .msg-bubble');
        if (!bubble || !this.messages.length) return;
        const atEnd = this.body.scrollHeight - this.body.scrollTop - this.body.clientHeight < 80;
        this.fill(bubble, this.messages.at(-1));
        if (atEnd) this.body.scrollTop = this.body.scrollHeight;
    }
}
