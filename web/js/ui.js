/** Small helpers to build the page. Text is always set as text, never as HTML. */

/**
 * Make an element: el('button', { class: 'btn', onclick: save }, 'Save')
 * Strings become text. Nested lists and empty values are allowed.
 */
export function el(tag, attributes = {}, ...children) {
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes)) {
        if (name.startsWith('on')) element.addEventListener(name.slice(2), value);
        else if (name === 'class') element.className = value;
        else if (typeof value === 'boolean' || name === 'value') element[name] = value;
        else if (value !== undefined && value !== null) element.setAttribute(name, value);
    }
    element.append(...children.flat(3).filter(child => child !== undefined && child !== null && child !== false));
    return element;
}

export function toast(message, kind = 'info') {
    const box = el('div', { class: `toast-message ${kind}`, role: kind === 'error' ? 'alert' : 'status' }, message);
    document.body.append(box);
    setTimeout(() => box.remove(), kind === 'error' ? 6000 : 3500);
}

/** Ask a question. Resolves to true or false; Escape means no. */
export function ask({ title, text, yes, no = 'Cancel', danger = false }) {
    return new Promise(resolve => {
        let answer = false;
        const choose = value => { answer = value; dialog.close(); };
        const dialog = el('dialog', { class: 'question', onclose: () => { dialog.remove(); resolve(answer); } },
            el('h3', {}, title),
            [text].flat().map(paragraph => el('p', {}, paragraph)),
            el('div', { class: 'actions' },
                el('button', { class: 'btn btn-secondary', type: 'button', onclick: () => choose(false) }, no),
                el('button', { class: `btn ${danger ? 'btn-danger' : 'btn-primary'}`, type: 'button', onclick: () => choose(true) }, yes)));
        document.body.append(dialog);
        dialog.showModal();
    });
}

export function clockTime(seconds) {
    return new Date(seconds * 1000).toLocaleTimeString();
}
