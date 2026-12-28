// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

export async function controlFetch(path: string, init: RequestInit = {}) {
    if (!/^\/api\/[a-z/]+$/.test(path)) throw new Error('Invalid control API path');
    return fetch(path, {...init, mode: 'same-origin', credentials: 'omit', redirect: 'error',
        cache: 'no-store', referrerPolicy: 'same-origin'});
}
