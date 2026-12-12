<div align="center">
    <img src="https://github.com/Mehver/iController/raw/main/docs/icon/256.png" width="20%" alt=""/>
    <h1>iController <code>v0.8.4</code></h1>
	<p>English | <a href='https://github.com/Mehver/iController/blob/main/docs/README-cn.md'>简体中文</a></p>
    <span>
        <a href='https://github.com/Mehver/iController/releases/tag/v0.8.4'><img src="https://img.shields.io/badge/Windows%20(x64)-v0.8.4-blue?logo=data:image/svg+xml;base64,PHN2ZyBoZWlnaHQ9IjI1MDAiIHByZXNlcnZlQXNwZWN0UmF0aW89InhNaWRZTWlkIiB3aWR0aD0iMjQ5MCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIiB2aWV3Qm94PSItMSAtMSAyNTggMjU5Ij48cGF0aCBkPSJNLTEtMWgyNTh2MjU5SC0xeiIvPjxwYXRoIGQ9Ik0wIDM2LjM1N0wxMDQuNjIgMjIuMTFsLjA0NSAxMDAuOTE0LTEwNC41Ny41OTVMMCAzNi4zNTh2LS4wMDF6bTEwNC41NyA5OC4yOTNsLjA4IDEwMS4wMDJMLjA4MSAyMjEuMjc1bC0uMDA2LTg3LjMwMiAxMDQuNDk0LjY3N3ptMTIuNjgyLTExNC40MDVMMjU1Ljk2OCAwdjEyMS43NGwtMTM4LjcxNiAxLjFWMjAuMjQ2ek0yNTYgMTM1LjZsLS4wMzMgMTIxLjE5MS0xMzguNzE2LTE5LjU3OC0uMTk0LTEwMS44NHoiIGZpbGw9IiNmZmYiLz48L3N2Zz4=" alt=""/></a>&nbsp;
        <a href='https://github.com/Mehver/iController/releases/tag/v0.5.1'><img src="https://img.shields.io/badge/MacOS%20(arm64)-v0.5.1-green?logo=Apple" alt=""/></a>&nbsp;
        <a href='https://github.com/Mehver/iController/releases/tag/v0.5.1'><img src="https://img.shields.io/badge/MacOS%20(x64)-v0.5.1-green?logo=Apple" alt=""/></a>
    </span>
</div>

## 1 Description

A host LAN controller software running on `Windows` and `macOS` (read description below) PC, enabling mobile phones to access a web page panel for PC control.

```mermaid
flowchart LR
    subgraph Phone["Mobile Phone"]
        Browser["Web Browser"]
    end
    subgraph Host["Host PC"]
        Controller(["iController Host App"]):::controller
        Functions["Mouse · Keyboard ·<br/>Volume · Brightness"]
        Controller -->|Native control| Functions
    end
    Browser <-->|LAN / HTTP| Controller
    classDef controller fill:#dff4ff,stroke:#168aad,stroke-width:2px,color:#0b3c49
```

<table>
    <tr>
        <td>
            <img src="https://github.com/Mehver/iController/raw/main/docs/A.png" width="390px" alt=""/>
        </td>
        <td>
            <img src="https://github.com/Mehver/iController/raw/main/docs/B.png" width="390px" alt=""/>
        </td>
        <td>
            <img src="https://github.com/Mehver/iController/raw/main/docs/C.png" width="390px" alt=""/>
        </td>
        <td>
            <img src="https://github.com/Mehver/iController/raw/main/docs/D.png" width="390px" alt=""/>
        </td>
    </tr>
</table>

<table>
<thead>
<tr><th><img src="https://github.com/Mehver/iController/raw/main/docs/E.png" alt=""/></th><th><img src="https://github.com/Mehver/iController/raw/main/docs/F.png" alt=""/></th></tr></thead>
<tbody></tbody>
</table>

### 1.1 Features

- [x] Touchpad control
- [x] Three mouse buttons (left, right, middle)
- [x] Mouse wheel scrolling
- [x] Directional pad
- [x] Keyboard input and text paste
- [x] System volume control
- [x] Display brightness control (Windows hardware-first with GUI overlay fallback; overlay-only and experimental Gamma modes)

## 2 Usage

See [saving and applying configuration](docs/configuration-apply.md)
for settings that take effect immediately, connection changes and troubleshooting.

### 2.1 Windows

Download portable application from the [Release](https://github.com/Mehver/iController/releases) page.

### 2.2 macOS

> [!IMPORTANT]
> Due to the introduction of additional features starting from `v0.6.0`, it is difficult to perfectly support macOS through the non-installation method. Therefore, the packaging files for macOS are temporarily not provided, `v0.5.1` is the last stable version that supports macOS.

For `v0.5.1`, you can download from the [Release v0.5.1](https://github.com/Mehver/iController/releases/tag/v0.5.1) page.

Note: For macOS, due to permission issues, the directly downloaded iController cannot be trusted by the system, the only solution at present is to open the switch of `Settings > Privacy & Security > Developer Tools > Terminal`.

<img src="https://github.com/Mehver/iController/raw/main/docs/1.jpg" width="50%" alt="">

## 3 Development

### 3.1 Requirements

- [Node.js](https://nodejs.org/en/) v22
- [Python](https://www.python.org/) v3.10.10

### 3.2 Frontend

All front-end development is carried out in the `./app/frontend/` directory. The final static ES6 front-end assets are generated using `npm run build`. In both development mode and during packaging, the backend can automatically route requests to the built resource path.

In `app/frontend`, install dependencies with `npm i`. Alternatively, the scripts in `tools/DevDockerEnv/` start a Node.js 22 Docker environment with pnpm. Run these scripts from their own directory; filenames containing `-p5173` expose the Vite development server's port 5173. The `node16` filenames are historical; the scripts use Node.js 22.

**Development**

```shell
npm start
```

**Build**

```shell
npm run build
```

### 3.3 Backend

Use a [Python virtual environment](https://docs.python.org/3/library/venv.html) on the desktop you want to control. Containers do not provide the same access to desktop input, display and audio devices. From `app/backend`, create the environment with `python -m venv venv` (or `python3` on macOS), then activate it:

You can either bind the virtual environment to your IDE or manually activate the virtual environment. For details, see the [official documentation](https://docs.python.org/3/library/venv.html#how-venvs-work). Specifically:

**Windows**

```shell
venv\Scripts\activate
```

**macOS**

```shell
source venv/bin/activate
```

Install dependencies with `python -m pip install -r requirements/iControllerGUI.txt` for the GUI, or `requirements/iControllerCLI.txt` for the CLI. The helper scripts in `tools/DevPyVenv/` also perform cleanup, so review them before use; they remove existing environments, build output, logs and the repository-root `config.yaml`.

For platform-specific development, see the [environment routing guide](docs/environment-routing.md).

### 3.4 Compile / Package

After building the frontend and installing backend dependencies, run `pyinstaller pyinstaller/iControllerGUI.spec` or `pyinstaller pyinstaller/iControllerCLI.spec` from `app/backend` in the activated environment. Build on the target operating system; building locally does not imply that current macOS releases are supported.

The `.bat` and `.sh` helpers in `tools/DevTestBuild/` automate frontend and backend builds and require Docker. **They delete existing environments, build output, logs, frontend dependencies (`node_modules`), local pnpm stores (`.pnpm-store`) and the repository-root `config.yaml` before building. Back up any settings you need first.** Python 3.10.10 is the recommended version; other 3.10.x versions have had compatibility issues.

## 4 Built With / Tech Stack

> All dependencies are open-source and licensed under permissive licenses. No copyleft (e.g., GPL, AGPL) components are included.

- Node.js
    - React.js
        - Material UI (https://github.com/mui/material-ui)
        - Prime React (https://github.com/primefaces/primereact)
        - React Color (https://github.com/casesandberg/react-color)
    - Lodash (https://github.com/lodash/lodash)
- Python
    - (≤v0.4.5) ~~Flask (https://github.com/pallets/flask)~~
    - (v0.5.0+) Quart (https://github.com/pallets/quart)
      - Hypercorn (https://github.com/pgjones/hypercorn)
    - PyAutoGUI (https://github.com/asweigart/pyautogui)
    - Pycaw (https://github.com/AndreMiras/pycaw)
    - Psutil (https://github.com/giampaolo/psutil)
    - PyInstaller (https://github.com/pyinstaller/pyinstaller)

## 5 License

This project is released under the BSD 3-Clause License. Code may be reused with proper attribution.

Copyright (c) 2024 Mehver (https://github.com/Mehver). All rights reserved.

All dependencies are open-source and licensed under permissive licenses. No copyleft (e.g., GPL, AGPL) components are included.
