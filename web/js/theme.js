/** The colours. This is the only thing that X-Recon stores in the browser. */

const KEY = 'xrecon_theme';
export const THEMES = { cyberpunk: 'Cyberpunk Neon (default)', dark: 'Stealth Dark', green: 'Matrix Green' };

export function currentTheme() {
    try {
        const saved = localStorage.getItem(KEY);
        return saved in THEMES ? saved : 'cyberpunk';
    } catch {
        return 'cyberpunk';
    }
}

export function applyTheme(name = currentTheme()) {
    for (const theme of Object.keys(THEMES)) document.body.classList.toggle(`theme-${theme}`, theme === name && theme !== 'cyberpunk');
}

export function saveTheme(name) {
    applyTheme(name);
    try {
        localStorage.setItem(KEY, name);
    } catch { /* storage is off: the theme lasts until the page closes */ }
}

/** Versions before 3.1 kept scan output, targets and chats of clients in the browser. */
export function removeOldData() {
    try {
        for (const key of ['xrecon_state', 'xrecon_model', 'xrecon_ai_model']) localStorage.removeItem(key);
    } catch { /* storage is off, so nothing was stored either */ }
}
