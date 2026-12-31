<div align="center">
    <img src="https://github.com/Mehver/iController/raw/main/docs/icon/256.png" width="20%" alt=""/>
    <h1>iController <code>v0.8.5</code></h1>
	<p>English | <a href='https://github.com/Mehver/iController/blob/main/docs/README-cn.md'>简体中文</a></p>
    <span>
        <a href='https://opensource.org/license/bsd-3-clause'><img src="https://img.shields.io/badge/License-BSD--3--Clause-blue.svg" alt=""/></a>&nbsp;
        <a href='https://github.com/the-shop/mitnc'><img src="https://img.shields.io/badge/License-MITNC--1.0-red.svg" alt=""/></a>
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

All front-end development is carried out in the `./app/frontend/` directory. The final static ES6 front-end assets are generated into `app/frontend/build` using `npm run build`. The Python server serves `app/frontend/build` in source runs and its bundled copy at the same relative path in packaged builds; run `npm run build` at least once before starting the source entry point.

In `app/frontend`, install dependencies with `npm i`. Alternatively, the scripts in `tools/DevDockerEnv/` start a Node.js 22 Docker environment with pnpm. Run these scripts from their own directory; filenames containing `-p5173` expose the Vite development server's port 5173. The `node16` filenames are historical; the scripts use Node.js 22.

**Development**

```powershell
npm start
```

**Build**

```powershell
npm run build
```

### 3.3 Backend

Python code is organized under `app/core/` and `app/core_ui/`:

- `app/core/icontroller_core/` — shared server runtime, HTTP routes, device controllers, configuration, logging and environment routing.
- `app/core/icontroller_presentation/` — presentation logic and logo shared by the CLI and desktop GUI.
- `app/core/icontroller_cli/` — CLI adapter.
- `app/core_ui/icontroller_desktop/` — Qt desktop GUI adapter; shared Qt forms live in `app/core_ui/forms/`.
- `app/core/iController.py` — source entry point that prompts for CLI or GUI and loads the corresponding package.
- `app/tests/` — Python test suite.

Desktop build orchestration lives in `app/build_desktop/` (`build.py`, PyInstaller specs, runtime hooks, requirements and assets). `app/build_web_gallery/gallery.py` is a placeholder for the planned static Web gallery; no Web/WASM build is currently provided.

Use a [Python virtual environment](https://docs.python.org/3/library/venv.html) on the desktop you want to control. Containers do not provide the same access to desktop input, display and audio devices. From `app/build_desktop`, create the environment with `python -m venv venv` (or `python3` on macOS), then activate it:

You can either bind the virtual environment to your IDE or manually activate the virtual environment. For details, see the [official documentation](https://docs.python.org/3/library/venv.html#how-venvs-work). Specifically:

**Windows**

```powershell
venv\Scripts\activate
```

**macOS**

```powershell
source venv/bin/activate
```

From `app/build_desktop`, install dependencies with `python -m pip install -r requirements/iControllerGUI.txt` for the GUI, or `requirements/iControllerCLI.txt` for the CLI. The Windows helper in `tools/DevPyVenv/` refuses to replace an existing `venv`.

Run `python app/core/iController.py` from the repository root, or run the script by absolute path from your preferred working directory. `config.toml`, legacy `config.yaml` and `logs/` are relative to that working directory. If `config.toml` is absent and a legacy `config.yaml` exists, configuration initialization migrates its settings to `config.toml`. If both exist, `config.toml` takes precedence. After successful initialization, the legacy file is renamed in place to `config.yaml.deprecated` (or `.deprecated.1`, `.deprecated.2`, etc. if needed). Failure to rename logs a warning but does not block initialization.

For platform-specific development, see the [environment routing guide](docs/environment-routing.md).

### 3.4 Compile / Package

After building the frontend and installing backend dependencies, run `pyinstaller spec/iControllerGUI.spec` or `pyinstaller spec/iControllerCLI.spec` from `app/build_desktop` in the activated environment. Build on the target operating system; building locally does not imply that current macOS releases are supported.

For the release ZIP, run `python -m app.build_desktop.build build win-x64-portable-gui --tag v0.8.5` from the repository root on x64 Windows (use `win-x64-portable-cli` for CLI). It uses the existing dependencies and frontend build and writes the ZIP to `app/build_desktop/dist/`. Run `python -m app.build_desktop.build list` to see all targets. Only `win-x64-portable-cli` and `win-x64-portable-gui` are currently supported; Windows installer, macOS/Linux portable and installer, and `web-gallery` targets are reserved and report `SKIPPED` with exit code 2. The release workflow in `.github/workflows/build-for-release.yml` builds the two Windows x64 portable variants.

Copy the source to a Windows local disk before running `tools/DevTestBuild/PyInstallerGUI.bat` or `PyInstallerCLI.bat`. These require Docker and use the default `python` (try Python 3.10.10). They install frontend dependencies with the frozen lockfile and create a fresh `local-build-*` directory for the environment and PyInstaller output, without deleting configuration or logs. The frontend build and dependency directories are updated in the source copy. Remove unwanted build directories manually after checking their contents. The GUI build checks the four Qt modules before packaging.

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

This project is released under both **`BSD 3-Clause License`** and **`MIT + NO CLAUDE License (MITNC-1.0)`**, which apply concurrently. Code may be reused with proper attribution and in compliance with both licenses.

Copyright (c) 2024 Mehver (https://github.com/Mehver). All rights reserved.

See [LICENSE](LICENSE) and [LICENSE-MITNC](LICENSE-MITNC) for the full license texts.

All dependencies are open-source and licensed under permissive licenses. No copyleft (e.g., GPL, AGPL) components are included.
