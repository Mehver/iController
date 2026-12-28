<div align="center">
    <h1>Security Policy</h1>
	<p>English | <a href='https://github.com/Mehver/iController/blob/main/docs/SECURITY-cn.md'>简体中文</a></p>
</div>

## Report a vulnerability

Use GitHub’s [Security → Advisories → Report a vulnerability](https://github.com/Mehver/iController/security/advisories/new) to submit a private report. **Do not open a public issue.** Include the affected version, environment, relevant settings, steps to reproduce and potential impact. Redact sensitive information from logs and screenshots.

Thank you for taking the time to report vulnerabilities and help keep iController users safe. I maintain iController on my own, so I can’t promise a bounty or a specific timeline for a response or fix. I appreciate your understanding.

## Secure access

**Use iController only on trusted networks. Never forward its port or expose it to the Internet.** Plaintext HTTP traffic can be read or modified in transit.

To keep local control lightweight and convenient, iController currently has no user authentication. Neither the IP whitelist nor the `Host`, `Origin` and `Content-Type` checks verify user identity.

- New configurations listen on all IPv4 interfaces (`HOST = "0.0.0.0"`), but the default whitelist allows only `127.0.0.1` and `localhost`.
- The whitelist and blacklist are independent. Only the selected list applies. **Blacklist mode is unsafe:** any device that can connect and is not blocked can control the host.
- Migration preserves explicit settings, including an empty blacklist that blocks nobody. Before starting, review `config.toml` or the GUI settings page. See [Controller access](docs/control-access.md).

## Development environment

I’m not aware of any obvious security risks in the current frontend (Vite) or backend (Python/PyInstaller) build tools. This is not a security guarantee for current or older versions. Review dependency updates and keep lockfiles in sync.
