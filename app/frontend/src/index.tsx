// SPDX-FileCopyrightText: 2024 Mehver (https://github.com/Mehver)
// SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0

import React from 'react';
import ReactDOM from 'react-dom/client';
import {ContextProvider} from './utils/Context';
import GeneralDidMount from "./components/GeneralDidMount";
import TopBar from "./components/TopBar";
import Screen from "./components/Screen";
import SideBar from "./components/SideBar";
import {defaultPrimaryColor, defaultSecondaryColor} from './utils/Theme';
import {canReloadPairing, hasPairing, loadPairing, subscribePairing} from './api/controlFetch';

loadPairing();
window.addEventListener('hashchange', () => {
    if (window.location.hash.startsWith('#pair=')) loadPairing();
});

const globalStyle = document.createElement("style");
globalStyle.innerHTML = `
html {
    overflow: hidden;
    width: 100%;
    height: 100%;
    background-color: ${defaultPrimaryColor};
}

.full-screen-background {
    background-color: ${defaultPrimaryColor};
    min-height: 100vh;
    min-width: 100vw;
    overflow: hidden;
}

body {
    background-color: ${defaultPrimaryColor};
    overflow: hidden;
    width: 100%;
    height: 100%;
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
}

code {
    font-family: source-code-pro, Menlo, Monaco, Consolas, 'Courier New',
    monospace;
}

.App {
    text-align: center;
}

.App-header {
    background-color: ${defaultSecondaryColor};
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-size: calc(10px + 2vmin);
    color: ${defaultPrimaryColor};
}

* {
    -webkit-user-select: none;
    -moz-user-select: none;
    -ms-user-select: none;
    user-select: none;
}
`;
document.head.appendChild(globalStyle);

let resizeTimer: ReturnType<typeof setTimeout>;
const handleResize = () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
        if (canReloadPairing()) window.location.reload();
    }, 500);
};

window.addEventListener('resize', handleResize);

const root = ReactDOM.createRoot(document.getElementById('root') as HTMLElement);

function Controller() {
    const paired = React.useSyncExternalStore(subscribePairing, hasPairing);
    if (!paired) return (
        <main style={{margin: '2rem', fontFamily: 'sans-serif', color: 'white'}}>
            <h1>iController</h1>
            <p>请扫描主机上当前的二维码，或打开配对链接。服务重启后需要重新配对。</p>
            <p>Scan the current QR code on the host or open its pairing link. Pair again after a server restart.</p>
        </main>
    );
    return <ContextProvider>
        <GeneralDidMount/>
        <TopBar/>
        <Screen/>
        <SideBar/>
    </ContextProvider>;
}

root.render(
    <React.StrictMode>
        <div className="App">
            <header className="App-header">
                <Controller/>
            </header>
        </div>
    </React.StrictMode>
);
