<div align="center">
    <h1>安全策略</h1>
	<p><a href='https://github.com/Mehver/iController/blob/main/SECURITY.md'>English</a> | 简体中文</p>
</div>

## 报告漏洞

请通过 GitHub 的 [Security → Advisories → Report a vulnerability](https://github.com/Mehver/iController/security/advisories/new) 私密提交报告，**不要创建公开 Issue**。请提供受影响的版本、运行环境、相关配置、复现步骤及潜在影响。附上日志或截图前，请隐去敏感信息。

衷心感谢您抽出时间报告漏洞，帮助我保护 iController 用户的安全。iController 由我个人维护，恕我无法承诺提供漏洞赏金或给出具体的响应及修复时限。感谢您的理解。

## 安全访问

**仅在可信网络中使用 iController，不要转发端口或将服务暴露到公网。** 明文 HTTP 流量可能在传输中被监听或篡改。

为保持本地控制轻量、便捷，iController 目前未引入用户身份认证。IP 白名单和 `Host`、`Origin`、`Content-Type` 检查都不能验证用户身份。

- 新配置默认监听所有 IPv4 接口（`HOST = "0.0.0.0"`），但默认白名单仅允许 `127.0.0.1` 和 `localhost`。
- 白名单和黑名单相互独立，仅当前选中的名单生效。**黑名单模式不安全**：任何能连接且未被拦截的设备都可以控制主机。
- 迁移旧配置时会保留显式设置，包括不拦截任何 IP 的空黑名单。启动前请检查 `config.toml` 或 GUI 配置页，详见[控制器访问](control-access.md)。

## 开发环境

目前，前端（Vite）和后端（Python/PyInstaller）构建工具暂无明显的已知安全风险。这并不保证当前或历史版本安全。请审查依赖更新，并同步维护锁文件。
