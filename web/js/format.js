/**
 * Turn an AI answer into HTML. The text comes from outside, so everything is
 * escaped, and only the tags written in this file can appear.
 */

const REPLACEMENTS = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const TOOLS = 'nmap|nikto|dirb|gobuster|ffuf|hydra|sqlmap|burp|metasploit|wireshark|nuclei|subfinder|httpx';

export function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, character => REPLACEMENTS[character]);
}

export function formatAnswer(text) {
    // Finished pieces of HTML wait in this list, so that later steps cannot change them.
    // Their places are marked with two characters that ordinary text does not use.
    const kept = [];
    const keep = html => `\uE000${kept.push(html) - 1}\uE001`;
    let rest = String(text).replace(/[\uE000\uE001]/g, '');

    // An answer that still comes in may hold a code block without an end
    rest = rest.replace(/\n*```(\w*)[^\n]*\n([\s\S]*?)(?:```\n*|$)/g, (_, language, code) => keep(
        `<div class="code-wrapper"><div class="code-lang">${escapeHtml(language || 'code')}</div>`
        + `<pre class="code-block">${escapeHtml(code)}</pre></div>`));
    rest = rest.replace(/\n*^[ \t]*Command:[ \t]*(.+)$\n*/gm, (_, command) => keep(
        `<div class="cmd-box"><span class="cmd-prefix">$</span> <span class="cmd-text">${escapeHtml(command.replace(/^`+|`+$/g, ''))}</span></div>`));
    rest = rest.replace(/`([^`\n]+)`/g, (_, code) => keep(`<code class="inline-code">${escapeHtml(code)}</code>`));
    rest = rest.replace(/https?:\/\/[^\s<>"'`)\]\uE000]+/g, found => {
        const url = found.replace(/[.,;:!?*]+$/, '');
        const link = `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" class="hl-link">${escapeHtml(url)}</a>`;
        return keep(link) + found.slice(url.length);
    });

    let html = escapeHtml(rest);
    html = html.replace(/\b(CVE-\d{4}-\d{4,})\b/gi, (_, name) => keep(`<span class="hl-cve">${name}</span>`));
    html = html.replace(new RegExp(`\\b(${TOOLS})\\b`, 'gi'), (_, name) => keep(`<span class="hl-tool">${name}</span>`));
    html = html.replace(/^#{1,6}\s+(.+)$/gm, '<strong>$1</strong>');
    html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*([^*\s][^*\n]*)\*/g, '<em>$1</em>');
    html = html.replace(/(^|\uE001)([ \t]*)[-*]\s+/gm, '$1$2• ');
    html = html.replace(/(^|\uE001)(\d+\.\s)/gm, '$1<span class="list-num">$2</span>');
    html = html.replace(/\n/g, '<br>');
    // A function as replacement: text such as $& has no special meaning then
    return html.replace(/\uE000(\d+)\uE001/g, (_, number) => kept[number] ?? '');
}
