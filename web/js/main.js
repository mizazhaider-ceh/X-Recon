/** Starts the page. */

import { api } from './api.js';
import { AIChat } from './components/AIChat.js';
import { Dashboard } from './components/Dashboard.js';
import { Reports } from './components/Reports.js';
import { Scanner } from './components/Scanner.js';
import { Settings } from './components/Settings.js';
import { router } from './router.js';
import { scanClient } from './scanClient.js';
import { applyTheme, removeOldData } from './theme.js';
import { el } from './ui.js';

const CONNECTION = { open: 'System online', closed: 'Connecting...', locked: 'Locked' };

function showConnection() {
    const state = scanClient.connection;
    document.querySelector('.sidebar .status-dot').classList.toggle('online', state === 'open');
    document.getElementById('connection-text').textContent = CONNECTION[state];
    if (state === 'locked') {
        document.getElementById('app-content').replaceChildren(el('div', { class: 'card', role: 'alert' },
            el('h2', { class: 'page-title' }, 'X-Recon was restarted'),
            el('p', {}, 'This page belongs to the server that was running before. Open the new link from the terminal to continue.')));
    }
}

removeOldData();
applyTheme();
router.register('dashboard', new Dashboard());
router.register('scanner', new Scanner());
router.register('reports', new Reports());
router.register('ai', new AIChat());
router.register('settings', new Settings());
router.start(document.getElementById('app-content'));
scanClient.listen(change => { if (change.connection) showConnection(); });
scanClient.connect();
api.getStatus().then(status => { document.getElementById('version').textContent = `v${status.version} WEB`; }, () => {});
