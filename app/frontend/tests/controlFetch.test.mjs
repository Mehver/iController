// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import vm from 'node:vm';

const src = new URL('../src/api/', import.meta.url);
const token = 'A'.repeat(43);
const other = 'B'.repeat(43);

function client(hash = '', storage = new Map()) {
    const requests = [];
    const location = {hash, pathname: '/', search: ''};
    const replacements = [];
    const window = {location, history: {replaceState(_state, _unused, url) {
        replacements.push(url);
        location.hash = '';
    }}, sessionStorage: {
        getItem: key => storage.get(key) ?? null,
        setItem: (key, value) => storage.set(key, value),
        removeItem: key => storage.delete(key),
    }};
    const context = vm.createContext({window, Headers, fetch: (path, options) =>
        new Promise(resolve => requests.push({path, options, resolve}))});
    const code = readFileSync(new URL('controlFetch.ts', src), 'utf8').replace(/^export /gm, '');
    vm.runInContext(stripTypeScriptTypes(code), context);
    const api = vm.runInContext('({loadPairing, hasPairing, canReloadPairing, subscribePairing, controlFetch})', context);
    api.loadPairing();
    return {api, requests, location, replacements, storage, context};
}

test('pairing fragment is scrubbed; refresh retains same-tab credential only', async () => {
    const first = client('#pair=' + token);
    assert.deepEqual(first.replacements, ['/']);
    const {api, requests} = client('', first.storage);
    const req = api.controlFetch('/api/keyboard/typewriting', {
        method: 'POST', headers: {'Content-Type': 'text/plain'}, body: 'test text',
    });
    const {path, options, resolve} = requests[0];
    assert.equal(path, '/api/keyboard/typewriting');
    assert.equal(options.headers.get('Authorization'), 'Bearer ' + token);
    assert.equal(options.headers.get('Content-Type'), 'text/plain');
    assert.equal(options.body, 'test text');
    assert.equal(options.mode, 'same-origin');
    assert.equal(options.credentials, 'omit');
    assert.equal(options.redirect, 'error');
    assert.equal(options.referrerPolicy, 'same-origin');
    resolve({status: 200});
    assert.equal((await req).status, 200);
    await assert.rejects(api.controlFetch('//other.invalid/api/test'), /Invalid control API path/);
    await assert.rejects(api.controlFetch('/api/system/info?token=' + token), /Invalid control API path/);
    await assert.rejects(client().api.controlFetch('/api/system/info'), /Pairing required/);
});

test('401 clears the current credential but not a newer pairing', async () => {
    const {api, location, requests, storage} = client('#pair=' + token);
    let notifications = 0;
    const unsubscribe = api.subscribePairing(() => notifications++);
    const stale = api.controlFetch('/api/system/info');
    location.hash = '#pair=' + other;
    api.loadPairing();
    requests[0].resolve({status: 401});
    await stale;
    assert.equal(api.hasPairing(), true);
    const current = api.controlFetch('/api/system/info');
    assert.equal(requests[1].options.headers.get('Authorization'), 'Bearer ' + other);
    requests[1].resolve({status: 401});
    await current;
    assert.equal(api.hasPairing(), false);
    assert.equal(storage.size, 0);
    assert.equal(notifications, 2);
    unsubscribe();
});

test('malformed links are cleared; restricted storage still supports in-memory pairing', () => {
    const invalid = client('#pair=' + token + 'X');
    assert.equal(invalid.api.hasPairing(), false);
    assert.deepEqual(invalid.replacements, ['/']);
    const restricted = client('#pair=' + token, {set() { throw new Error('storage blocked'); }});
    assert.equal(restricted.api.hasPairing(), true);
    assert.equal(restricted.api.canReloadPairing(), false);
});
