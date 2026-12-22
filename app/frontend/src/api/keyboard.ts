// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import {controlFetch} from './controlFetch';

export const api_keyboard_buttons = (signal: string): Promise<void> => {
    return controlFetch('/api/keyboard/buttons', {
        method: 'POST',
        headers: {
            'Content-Type': 'text/plain',
        },
        body: signal,
    })
        .then(response => {
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return response.json();
        })
        .then(data => console.log('Success:', data))
        .catch((error) => {
            console.error('Error:', error);
            throw error;
        });
};

export const api_keyboard_typewriting = (text: string): Promise<void> => {
    return controlFetch('/api/keyboard/typewriting', {
        method: 'POST',
        headers: {
            'Content-Type': 'text/plain',
        },
        body: text,
    })
        .then(response => {
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return response.json();
        })
        .then(data => console.log('Success:', data))
        .catch((error) => {
            console.error('Error:', error);
            throw error;
        });
};

export const api_keyboard_pastetext = (text: string): Promise<void> => {
    return controlFetch('/api/keyboard/pastetext', {
        method: 'POST',
        headers: {
            'Content-Type': 'text/plain',
        },
        body: text,
    })
        .then(response => {
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            return response.json();
        })
        .then(data => console.log('Success:', data))
        .catch((error) => {
            console.error('Error:', error);
            throw error;
        });
};
