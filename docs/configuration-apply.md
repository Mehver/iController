# Saving and applying configuration

After saving settings or reloading `config.toml`, the Settings page shows the
result. Most settings take effect without closing the application. Changing the
service address or port briefly restarts HTTP, so connected phones may disconnect.

[简体中文](configuration-apply.zh-CN.md)

When `config.toml` is absent and a legacy `config.yaml` exists, configuration
initialization migrates its settings to `config.toml`. If both exist, `config.toml`
takes precedence. After successful initialization, the legacy file is renamed in
place to `config.yaml.deprecated`, or `.deprecated.1`, `.deprecated.2`, etc. if
needed. Rename failures log a warning without blocking initialization.

## Save and reload

| Action/change | Application and feedback |
| --- | --- |
| Save | Write the configuration file, then apply settings. The page shows that application is in progress until background work finishes. |
| Reload from file | Read the file, update and validate the form, then apply settings. Any failed step shows an error. A brightness mode that has not been applied successfully can be retried by saving or reloading again. |
| Invalid form, write/read/parse failure | Show failure and keep the Settings window open, without leaving the previous success message visible. |
| Controls, logging, IP lists | Apply to subsequent operations/requests without restarting HTTP. Logging still follows the configured logging policy. |
| GUI language/theme | Apply live. The result is retained and translated, not erased by language changes. |
| Brightness mode (`Brightness.MODE`) | Apply in the background, clearing the old software effect before switching. Saving unrelated settings does not reset brightness. |
| Change `HOST`/`PORT` while the service is running or starting | Automatically stop the service and start it with the latest saved address and port, without a confirmation dialog. If you save several times, the latest values are used. |
| HOST/PORT changes while stopped | Update startup defaults only; do not automatically start the service. |
| The new address or port fails to start | Try to restore the previous service once. The result tells you whether it was restored; the new configuration remains saved in the file. |
| Manual stop or quit | During the stop phase of an automatic restart, click the power button to cancel the next start. The button is disabled during an ordinary stop. Quitting also cancels any queued restart. |
| Edit a setting again | Clear the previous result and details to avoid confusing them with the current edits. Focusing a field or switching languages does not clear the result. |

Brightness modes are `0` = hardware-first/GUI overlay fallback, `1` = overlay-only,
`2` = experimental Gamma. Abnormal termination in Gamma mode can leave a tint;
manual display calibration may be needed.

After editing the file externally, use **Reload from file**. Starting the GUI
service uses the configuration already loaded in memory; it does not reread the file.

## Address, port and phone connections

Only an **actual change to `HOST` or `PORT` in Settings** triggers an automatic restart. When
the service is stopped only the configuration is saved and no start is requested.
Saving other settings does not replace a service address you started manually
from the main panel. The panel keeps your detected/custom address choice, custom
IP and any separately edited port. A panel port still equal to the old configured
port follows the new default. When you change the configured address or port,
the service uses the new configuration even if the panel has
unapplied custom values; the panel continues to mark those values as not yet applied.

`IP_CHECK_MODE`, `IP_BLACKLIST` and `IP_WHITELIST` take effect together on the
next request after a successful save or reload, without restarting the listener.
The lists are independent. Validation or write failure leaves active rules unchanged.
After a bind change, reconnect using the updated [URL or QR code](control-access.md).

`127.0.0.1`, `localhost` (local clients only) and `0.0.0.0` are supported GUI
Config bind choices, along with IPv4 addresses. Loopback addresses cannot be used
by a phone. For `0.0.0.0`, the QR code uses the detected LAN IP.
GUI startup confirmation does not support port zero, IPv6 or Unix sockets.

## Recovering from failures

When one save changes both brightness and the service, the result waits for both.
Details of any failures appear in the tooltip and logs.

- **Port occupied, address unavailable or service start failed:** after fixing
  the cause, saving or reloading the same target again retries once; the
  automatic flow never loops retries. If the old service was restored, it keeps
  the newly committed IP rules.
- **Brightness application failed:** check platform, driver and display support
  for the selected mode, then retry saving or reloading. An application-restart
  hint does not guarantee a fix for driver problems or Gamma calibration.
- **Service thread failed to close:** restart the application as requested.
  That worker cannot be reused to start the service.

## Development and testing notes

Success is not announced before binding. The GUI worker wraps the event loop's
`create_server` call and checks the server returned to the Hypercorn serve task.
It resolves the requested IPv4/localhost bind and verifies that a serving socket
has the expected address, address family and port.
Wildcard `0.0.0.0` must match a wildcard socket, not merely any socket on that
port. GUI port zero, IPv6 and Unix listener configurations are not supported by
this GUI confirmation path. Startup must not have already exited. Quart
`before_serving` alone is not a listen confirmation. The stopped snapshot is
sent only after the old event loop closes; the next start is queued to the Qt
worker. Listener application ends at confirmed readiness. Later health failures
update the panel state and logs only; they do not rewrite a finished or newer
save/reload hint. In-flight automatic restarts still report to the latest save
merged into that restart. Readiness is not a promise of permanent health.

Combined failures retain all reasons, including independent brightness/runtime
restart requirements. A brightness generation identifies a committed mode change:
the number increments when the mode changes, including when it changes back to an
earlier value. This lets the GUI ignore completion of an older operation. A failed
pending generation can be retried; applying an already applied generation does not
repeat the old mode's cleanup. Reloading validates HOST, PORT and IP lists before
writing/publishing; validation failure keeps the old HTTP policy.
`Config.init` can still publish a brightness mode generation for later
retry, so a reload failure does not imply that every in-memory field rolled back.

Configuration operations have no cross-process lock; avoid editing the same file
from multiple processes. Unit tests using asyncio test doubles do not replace
integration tests with real Qt, Hypercorn and network connections on Windows.
Native I/O that never returns cannot be safely terminated.
