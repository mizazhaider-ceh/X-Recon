import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ScanStore } from '../../web/js/scanStore.js';

const state = (n, name, extra = {}) => ({ type: 'state', n, at: 1, state: name, scan: 1, target: 'a.example', modules: ['port_scanner'], ...extra });
const output = (n, text, stream = 'normal') => ({ type: 'output', n, at: 1, scan: 1, module: 'port_scanner', text, stream });
const moduleEvent = (n, result) => ({ type: 'module', n, at: 1, scan: 1, module: 'port_scanner', name: 'Fast port scan', result, seconds: 1.5 });
const hello = (run, now, last = 0) => ({ type: 'hello', run, last, state: now });

function started() {
    const store = new ScanStore();
    store.apply(hello('r1', { type: 'state', state: 'idle', scan: 0 }));
    store.apply(state(1, 'running'));
    return store;
}

test('only the server decides that a scan has ended', () => {
    const store = started();
    store.apply(output(2, 'All Scan Tasks Completed [ERROR] Finished'));
    assert.equal(store.state, 'running');
    assert.equal(store.active, true);
    store.apply(state(3, 'stopping'));
    assert.equal(store.active, true);
    store.apply(state(4, 'stopped'));
    assert.equal(store.active, false);
});

test('a finished scan with a failed module is not a success', () => {
    const store = started();
    store.apply(state(2, 'finished', { results: { port_scanner: 'failed', dns_scanner: 'done' } }));
    assert.equal(store.outcome().kind, 'warning');
    assert.match(store.outcome().text, /1 of 2/);
    const good = started();
    good.apply(state(2, 'finished', { results: { port_scanner: 'done' } }));
    assert.equal(good.outcome().kind, 'success');
});

test('repeated events are ignored', () => {
    const store = started();
    store.apply(output(2, 'one'));
    const count = store.lines.length;
    assert.deepEqual(store.apply(output(2, 'one')), []);
    assert.equal(store.lines.length, count);
    assert.equal(store.last, 2);
});

test('the same server is continued, another server starts empty', () => {
    const store = started();
    store.apply(output(2, 'one'));
    assert.deepEqual(store.catchUp(), { type: 'catch_up', run: 'r1', after: 2 });
    store.apply(hello('r1', state(5, 'running'), 5));
    assert.equal(store.last, 2);
    assert.equal(store.lines.some(line => line.text === 'one'), true);
    store.apply(hello('r2', { type: 'state', state: 'idle', scan: 0 }));
    assert.equal(store.lines.length, 0);
    assert.deepEqual(store.catchUp(), { type: 'catch_up', run: 'r2', after: 0 });
    assert.equal(store.state, 'idle');
});

test('error text gets its own colour, and lost lines are mentioned', () => {
    const store = started();
    assert.equal(store.apply(output(2, 'x', 'error'))[0].kind, 'error');
    assert.match(store.apply({ type: 'gap', missed: 12 })[0].text, /12/);
});

test('progress is shown but not kept', () => {
    const store = started();
    store.apply(moduleEvent(2, 'started'));
    const count = store.lines.length;
    store.apply({ type: 'progress', scan: 1, module: 'port_scanner', text: '50%' });
    assert.equal(store.progress, '50%');
    assert.equal(store.lines.length, count);
    store.apply(moduleEvent(3, 'done'));
    assert.equal(store.progress, '');
});

test('the list of lines does not grow for ever', () => {
    const store = started();
    for (let n = 2; n < 7000; n += 1) store.apply(output(n, `line ${n}`));
    assert.equal(store.lines.length, 5000);
    assert.equal(store.lines.at(-1).text, 'line 6999');
});

test('unknown messages are ignored', () => {
    const store = started();
    for (const message of [null, 5, {}, { type: 'new' }, []]) assert.deepEqual(store.apply(message), []);
});
