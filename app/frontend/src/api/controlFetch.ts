// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

const storageKey = 'icontroller.pairing';
const valid = (value: string | null): value is string =>
    value !== null && value.length === 43 && /^[A-Za-z0-9_-]+$/.test(value);
let token: string | null = null;
const listeners = new Set<() => void>();

function setToken(next: string | null) {
    token = next;
    try {
        if (next === null) window.sessionStorage.removeItem(storageKey);
        else window.sessionStorage.setItem(storageKey, next);
    } catch { /* Storage can be disabled; keep pairing in memory. */ }
    listeners.forEach(listener => listener());
}

export function loadPairing() {
    const hash = window.location.hash;
    if (hash.startsWith('#pair=')) {
        const candidate = hash.slice('#pair='.length);
        window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
        setToken(valid(candidate) ? candidate : null);
    } else {
        try {
            const saved = window.sessionStorage.getItem(storageKey);
            setToken(valid(saved) ? saved : null);
        } catch { /* Unavailable storage. */ }
    }
}

export function subscribePairing(listener: () => void) {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
}

export const hasPairing = () => token !== null;
export function canReloadPairing() {
    try { return token === null || window.sessionStorage.getItem(storageKey) === token; }
    catch { return token === null; }
}

export async function controlFetch(path: string, init: RequestInit = {}) {
    if (!/^\/api\/[a-z/]+$/.test(path)) throw new Error('Invalid control API path');
    const sent = token;
    if (sent === null) throw new Error('Pairing required');
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${sent}`);
    const response = await fetch(path, {...init, headers, mode: 'same-origin',
        credentials: 'omit', redirect: 'error', cache: 'no-store', referrerPolicy: 'same-origin'});
    if (response.status === 401 && token === sent) setToken(null);
    return response;
}
