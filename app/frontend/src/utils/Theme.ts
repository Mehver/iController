// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

export let defaultPrimaryColor: string = '#6DF';
export let defaultSecondaryColor: string = '#333';

export const convertHexToRGBA = (hex: string, opacity?: number): string | null => {
    let tempHex = hex.replace('#', '');
    if (tempHex.length === 3) {
        tempHex = tempHex.split('').map((hex) => hex + hex).join('');
    } else if (tempHex.length !== 6) {
        return null;
    }
    const r = parseInt(tempHex.substring(0, 2), 16);
    const g = parseInt(tempHex.substring(2, 4), 16);
    const b = parseInt(tempHex.substring(4, 6), 16);

    return `rgba(${r}, ${g}, ${b}, ${opacity})`;
};

export const updateColorCSS = (primaryColor: string, secondaryColor: string): void => {
    const metaThemeColor = document.querySelector("meta[name=theme-color]");
    if (metaThemeColor) {
        metaThemeColor.setAttribute("content", primaryColor);
    }
    const html = document.querySelector("html");
    const body = document.querySelector("body");
    const fullScreenBackground = document.querySelector(".full-screen-background");
    const appHeader = document.querySelector(".App-header");
    if (html) {
        html.style.backgroundColor = primaryColor;
    }
    if (body) {
        body.style.backgroundColor = primaryColor;
    }
    if (fullScreenBackground) {
        (fullScreenBackground as HTMLElement).style.backgroundColor = primaryColor;
    }
    if (appHeader) {
        (appHeader as HTMLElement).style.color = primaryColor;
        (appHeader as HTMLElement).style.backgroundColor = secondaryColor;
    }
}
