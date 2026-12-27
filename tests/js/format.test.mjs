import assert from 'node:assert/strict';
import { test } from 'node:test';
import { escapeHtml, formatAnswer } from '../../web/js/format.js';

/** Every tag in the HTML, read strictly: only what formatAnswer may produce. */
function tags(html) {
    return [...html.matchAll(/<(\/?)([a-z0-9]+)((?:\s+[a-z-]+="[^"<>]*")*)\s*>/g)].map(match => match[0]);
}

test('escapeHtml covers quotes', () => {
    assert.equal(escapeHtml(`<a b="c" d='e'>&`), '&lt;a b=&quot;c&quot; d=&#39;e&#39;&gt;&amp;');
});

const attacks = [
    '<img src=x onerror=alert(1)>',
    'https://a.example/"onmouseover="alert(1)',
    "https://a.example/'onmouseover='alert(1)",
    '`"><script>alert(1)</script>`',
    '```js"onclick="x\n<script>alert(1)</script>\n```',
    '**<b onclick=x>**',
    'Command: <img src=x onerror=alert(1)>',
    '[x](javascript:alert(1))',
    '\uE0000\uE001 \uE00099\uE001',
    '# <script>x</script>',
];
for (const attack of attacks) {
    test(`stays text: ${JSON.stringify(attack)}`, () => {
        const html = formatAnswer(attack);
        const allowed = tags(html).join('');
        const left = html.replace(/<(\/?)([a-z0-9]+)((?:\s+[a-z-]+="[^"<>]*")*)\s*>/g, '');
        assert.ok(!/[<>]/.test(left), `unexpected tag in ${html}`);
        assert.ok(!/\son[a-z]+=/.test(allowed), html);
        assert.ok(!/javascript:/.test(allowed), html);
        assert.ok(!/<(script|img|iframe|b )/.test(allowed), html);
    });
}

test('code keeps its characters and gets no other formatting', () => {
    const html = formatAnswer('```bash\nnmap -A **x** https://a.example\n```');
    assert.match(html, /<pre class="code-block">nmap -A \*\*x\*\* https:\/\/a\.example\n<\/pre>/);
});

test('an unfinished code block is shown while the answer still comes in', () => {
    assert.match(formatAnswer('```bash\nnmap <x'), /<pre class="code-block">nmap &lt;x<\/pre>/);
});

test('a link to a tool name stays whole', () => {
    assert.match(formatAnswer('See https://nmap.org/book, please.'), /<a href="https:\/\/nmap\.org\/book"[^>]*>https:\/\/nmap\.org\/book<\/a>, please\./);
});

test('commands, bold, lists and headings', () => {
    const html = formatAnswer('## Title\n**bold** and *soft*\n1. one\n- two\nCommand: `nmap -sV a.example`');
    for (const part of ['<strong>Title</strong>', '<strong>bold</strong>', '<em>soft</em>', 'cmd-box', 'nmap -sV a.example']) {
        assert.ok(html.includes(part), `${part} not in ${html}`);
    }
});

test('dollar signs do not disturb the text', () => {
    assert.ok(formatAnswer('`$&` and `$1` cost $5').includes('$&amp;'));
});

test('no empty lines around blocks', () => {
    const html = formatAnswer('before\n\n```\ncode\n```\n\nbetween\n\nCommand: ls\n\nafter');
    assert.ok(!html.includes('<br>'), html);
});

test('a list right after a code block is still a list', () => {
    assert.equal(formatAnswer('```\ncode\n```\n1. one\n2. two').match(/list-num/g).length, 2);
});
