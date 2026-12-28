import test from 'node:test';
import assert from 'node:assert/strict';
import {controlFetch} from '../src/api/controlFetch.ts';

test('direct control without storage, bootstrap or credentials', async t => {
    const fetch = t.mock.method(globalThis, 'fetch', () => new Response(null, {status: 403}));
    const body = new Uint8Array([1, 2]);
    for (const path of ['/api/system/info', '/api/touchpad']) {
        const response = await controlFetch(path, path.endsWith('info') ? {} : {method: 'POST', body});
        assert.equal(response.status, 403);
        const [url, options] = fetch.mock.calls.at(-1).arguments;
        assert.equal(url, path);
        assert.equal(options.mode, 'same-origin');
        assert.equal(options.credentials, 'omit');
        assert.equal(options.redirect, 'error');
        assert.equal(new Headers(options.headers).has('Authorization'), false);
    }
    assert.equal(fetch.mock.calls[1].arguments[1].body, body);
    for (const path of ['//other.invalid/api/test', '/api/test?q=x', '/api/test#x'])
        await assert.rejects(controlFetch(path), /Invalid control API path/);
    assert.equal(fetch.mock.callCount(), 2);
});
