<div align="center">
    <img src="https://github.com/Mehver/iController/raw/main/docs/icon/256.png" width="20%" alt=""/>
    <h1>iController <code>v0.8.5</code></h1>
	<p><a href='https://github.com/Mehver/iController/blob/main/README.md'>English</a> | 简体中文</p>
    <span>
        <a href='https://opensource.org/license/bsd-3-clause'><img src="https://img.shields.io/badge/License-BSD--3--Clause-blue.svg" alt=""/></a>&nbsp;
        <a href='https://github.com/the-shop/mitnc'><img src="https://img.shields.io/badge/License-MITNC--1.0-red.svg" alt=""/></a>
    </span>
</div>

## 1 描述

一个在 `Windows` 或 `macOS` (见下方注释) 主机上运行的简易服务器，同一局域网下的手机连接后可以通过网页实现触摸板和键盘的操作。

```mermaid
flowchart LR
    subgraph Phone["手机"]
        Browser["Web 浏览器"]
    end
    subgraph Host["主机"]
        Controller(["iController 主机端应用"]):::controller
        Functions["鼠标 · 键盘 ·<br/>音量 · 亮度"]
        Controller -->|本机控制| Functions
    end
    Browser <-->|局域网 / HTTP| Controller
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

### 1.1 功能

- [x] 触摸板控制
- [x] 三个鼠标按钮（左键、右键、中键）
- [x] 鼠标滚轮滚动
- [x] 方向键
- [x] 键盘输入与文本粘贴
- [x] 系统音量控制
- [x] 显示器亮度控制（Windows 硬件优先、GUI 遮罩回退；可选仅遮罩及实验性 Gamma）

## 2 使用方法

哪些设置会立即生效、修改地址后如何重新连接，以及失败时如何处理，见[配置应用指南](configuration-apply.zh-CN.md)。

### 2.1 Windows

从 [Release](https://github.com/Mehver/iController/releases) 页面下载免安装程序。

### 2.2 macOS

> [!IMPORTANT]
> 由于 `v0.6.0` 开始引入了额外的功能，macOS 上通过免安装的方式难以完美支持，因此暂时不再提供 macOS 版本的打包文件。目前 `v0.5.1` 将会是 macOS 一个临时的最终版本，后续版本将会首先在 Windows 上推出进行测试。

从 [Release v0.5.1](https://github.com/Mehver/iController/releases/tag/v0.5.1) 页面下载免安装程序。

注意：对于 `macOS`，由于权限问题，直接下载的 iController 无法被系统信任，目前唯一的解决方法是打开 `设置 > 隐私与安全性 > 开发者工具 > 终端` 这一开关。

<img src="https://github.com/Mehver/iController/raw/main/docs/1.jpg" width="50%" alt="">

## 3 开发

### 3.1 开发环境

- [Node.js](https://nodejs.org/en/) v22
- [Python](https://www.python.org/) v3.10.10

### 3.2 前端

所有前端开发都在 `./app/frontend/` 文件夹下进行。最终通过 `npm run build` 将静态 ES6 前端资源生成到 `app/frontend/build`。Python 服务在源码运行时提供 `app/frontend/build` 中的资源，打包后使用同一相对路径的内置副本；从源码启动入口前请至少执行一次 `npm run build`。

在 `app/frontend` 中执行 `npm i` 安装依赖。也可以使用 `tools/DevDockerEnv/` 中的脚本启动带有 pnpm 的 Node.js 22 Docker 环境。请在脚本所在目录运行；文件名包含 `-p5173` 的脚本会映射 Vite 开发服务器的 5173 端口。文件名中的 `node16` 是历史命名，脚本实际使用 Node.js 22。

**开发**

```powershell
npm start
```

**Build**

```powershell
npm run build
```

### 3.3 后端

Python 代码位于 `app/core/` 和 `app/core_ui/`：

- `app/core/icontroller_core/` — 共享服务运行组件、HTTP 路由、设备控制、配置、日志和环境路由。
- `app/core/icontroller_presentation/` — CLI 与桌面 GUI 共用的展示逻辑和 logo。
- `app/core/icontroller_cli/` — CLI 适配包。
- `app/core_ui/icontroller_desktop/` — Qt 桌面 GUI 适配包；共享 Qt 表单位于 `app/core_ui/forms/`。
- `app/core/iController.py` — 源码入口，选择 CLI 或 GUI 后加载对应包。
- `app/tests/` — Python 测试套件。

桌面构建编排位于 `app/build_desktop/`（`build.py`、PyInstaller spec、运行时 hook、依赖清单和资源）。`app/build_web_gallery/gallery.py` 是预留的静态 Web 画廊占位；当前不提供 Web/WASM 构建。

请在需要控制的桌面系统上使用 [Python 虚拟环境](https://docs.python.org/zh-cn/3/library/venv.html)。容器无法提供与本机相同的桌面输入、显示器和音频设备访问能力。在 `app/build_desktop` 中执行 `python -m venv venv`（macOS 使用 `python3`）创建环境，再按以下方式激活：

你可以通过IDE绑定虚拟环境或手动进入虚拟环境。详情可见[官方文档](https://docs.python.org/zh-cn/3/library/venv.html#how-venvs-work)，具体而言：

**Windows**

```powershell
venv\Scripts\activate
```

**macOS**

```powershell
source venv/bin/activate
```

在 `app/build_desktop` 安装依赖：GUI 使用 `python -m pip install -r requirements/iControllerGUI.txt`，CLI 则使用 `requirements/iControllerCLI.txt`。`tools/DevPyVenv/` 下的 Windows 辅助脚本不会覆盖已有 `venv`。

在仓库根目录执行 `python app/core/iController.py`，也可以在选定的工作目录通过绝对路径运行该入口。`config.toml`、旧版 `config.yaml` 和 `logs/` 都相对于运行时工作目录。如果 `config.toml` 不存在而旧版 `config.yaml` 存在，配置初始化会将其设置迁移到 `config.toml`；两者同时存在时优先使用 `config.toml`。初始化成功后，旧文件会在原目录改名为 `config.yaml.deprecated`（如已存在则依次使用 `.deprecated.1`、`.deprecated.2` 等）；改名失败只记录警告，不阻断初始化。

添加平台相关功能时，可参考[环境路由开发指南（英文）](environment-routing.md)。

### 3.4 编译 / 打包

构建前端并安装后端依赖后，在已激活虚拟环境的 `app/build_desktop` 目录执行 `pyinstaller spec/iControllerGUI.spec` 或 `pyinstaller spec/iControllerCLI.spec`。请在目标操作系统上打包；能在本地构建不代表当前版本提供 macOS 支持。

如需生成发布用 ZIP，在 x64 Windows 上从仓库根目录执行 `python -m app.build_desktop.build build win-x64-portable-gui --tag v0.8.5`（CLI 改用 `win-x64-portable-cli`）。该命令使用已安装的依赖和已构建的前端，将 ZIP 写入 `app/build_desktop/dist/`。运行 `python -m app.build_desktop.build list` 可查看全部目标。当前仅支持 `win-x64-portable-cli` 和 `win-x64-portable-gui`；Windows installer、macOS/Linux portable 和 installer 以及 `web-gallery` 均为预留目标，返回 `SKIPPED` 和退出码 2，不生成产物。发布流程位于 `.github/workflows/build-for-release.yml`，会构建上述两个 Windows x64 portable 目标。

先将源码复制到 Windows 本地磁盘，再运行 `tools/DevTestBuild/PyInstallerGUI.bat` 或 `PyInstallerCLI.bat`。脚本需要 Docker，使用默认 `python`（可先尝试 Python 3.10.10），以前端锁文件冻结模式安装依赖，并在新的 `local-build-*` 目录中创建环境和 PyInstaller 产物，不删除配置或日志。源码副本中的前端构建和依赖目录会被更新；确认内容后可手动删除不需要的构建目录。GUI 打包前会检查四个 Qt 模块。

## 4 使用的技术栈

> 本项目所使用的全部依赖均为开源组件，且均基于宽松许可协议（如 MIT、BSD、Apache）。未包含任何具有传染性（如 GPL、AGPL）授权条款的组件。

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

## 5 许可证

本项目同时采用 **`BSD 3-Clause License`** 与 **`MIT + NO CLAUDE License (MITNC-1.0)`** 发布，两种协议并列适用，需同时遵守。代码可以在注明出处且同时遵守两种协议的前提下自由使用与再发布。

Copyright (c) 2024 Mehver (https://github.com/Mehver). All rights reserved.

完整协议文本见 [LICENSE](../LICENSE) 与 [LICENSE-MITNC](../LICENSE-MITNC)。

本项目所使用的全部依赖均为开源组件，且均基于宽松许可协议（如 MIT、BSD、Apache）。未包含任何具有传染性（如 GPL、AGPL）授权条款的组件。

This project is released under both **`BSD 3-Clause License`** and **`MIT + NO CLAUDE License (MITNC-1.0)`**, which apply concurrently. Code may be reused with proper attribution and in compliance with both licenses.

All dependencies are open-source and licensed under permissive licenses. No copyleft (e.g., GPL, AGPL) components are included.
