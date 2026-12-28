# Controller access / 控制器访问

New configurations bind `0.0.0.0` and use `IP_CHECK_MODE="whitelist"` with `127.0.0.1` and `localhost` only. In IP lists, `localhost` matches only `127.0.0.1` and `::1`. Other devices reach the listener but are rejected until their IP is added to the whitelist. For a phone, add its IP to the whitelist, then scan the QR, enter the displayed HTTP URL or use a bookmark. If LAN detection fails for `0.0.0.0`, bind the actual LAN IP instead.

**There is no user authentication. Blacklist mode is unsafe: every reachable device not listed can control the host.** Migration preserves explicit addresses and filters, including an empty blacklist that blocks nobody. Review existing settings before starting. Use only a trusted network: HTTP traffic can be read or altered. Never forward the port or expose it to the Internet. On each service start, the console log prints the active IP mode and its list (`[ip], [ip]`), the brightness strategy and any experimental brightness warning as one block framed by `=` divider lines.

新配置默认监听 `0.0.0.0`，默认白名单为 `127.0.0.1` 和 `localhost`。名单中的 `localhost` 只匹配 `127.0.0.1` 和 `::1`。其他设备可以连接到监听端口，但在其 IP 加入白名单前会被拒绝。手机连接时，先将手机 IP 加入白名单，再扫码、手输显示的 HTTP 地址或打开收藏夹直接连接。监听 `0.0.0.0` 时若无法检测局域网地址，请改为指定实际局域网 IP。

**本服务没有用户认证。黑名单模式不安全：所有能连接且未列入黑名单的设备均可控制主机。** 迁移保留已有监听地址及显式规则，旧空黑名单不阻止任何 IP。启动前请检查旧配置。明文 HTTP 可被监听或篡改，仅在可信网络使用，不要转发端口或暴露到公网。每次服务启动时，控制台日志会用 `=` 分割线包裹并输出当前 IP 模式及对应名单（格式为 `[ip], [ip]`）、当前亮度策略以及实验性亮度警告。

## HTTP API

IP filtering runs first. Host must match the accepted address and port (or `localhost` on loopback). Cross-origin API calls and OPTIONS are rejected. POST requires a matching `Origin` or `Sec-Fetch-Site: same-origin`. Use `text/plain` except for `/api/touchpad` (`application/octet-stream`) and `/api/touchpad/reposition` (no body or Content-Type).

先检查来源 IP。Host 必须匹配实际接收连接的地址和端口（回环也可用 `localhost`）。拒绝跨源 API 请求和 OPTIONS。POST 须提供同源 `Origin` 或 `Sec-Fetch-Site: same-origin`。请求类型为 `text/plain`，但 `/api/touchpad` 使用 `application/octet-stream`，`/api/touchpad/reposition` 不带请求体或 Content-Type。
