# Environment routing

This guide is for contributors adding platform-specific features or working on
application startup and packaging. `EnvContext` describes the runtime environment;
`EnvironmentRouter` selects explicitly registered implementations for volume,
brightness, input and frontend resources. Unsupported environments use a declared
fallback, while initialization failures are reported rather than silently retried
with a different implementation. WASM execution is not supported.

## Composition and selection

CLI/GUI entrypoints call `configure_environment(host='cli'/'qt_gui')` before
warmup or server startup. The frozen context contains OS, host and packaging
facts only. Repeating the same configuration is safe; changing it requires a
new process. Direct legacy factory use without configuration commits the CLI
default (or the frozen host marker). Tests should build and inject a separate
router, not reconfigure process state.

`bootstrap.py` is the explicit feature table; there is no plugin discovery.
Every feature must first declare a safe fallback factory. Its returned provider
must explicitly inherit `FallbackProvider`; `UnsupportedFeature` already does.
For example, this registers a feature using the router API:

```python
from icontroller_core.environment import EnvContext
from icontroller_core.environment.bootstrap import UnsupportedVolume
from icontroller_core.environment.router import EnvironmentRouter

def unsupported_volume(*, context):
    return UnsupportedVolume('volume', context)

def windows_volume(*, context):
    from icontroller_core.volume_controller.windows import WindowsVolumeController
    return WindowsVolumeController()

context = EnvContext('UnknownOS', 'preview', 'source')
router = EnvironmentRouter(context)
router.register('volume', fallback=unsupported_volume)
router.bind('volume', windows_volume,
            os_name='Windows', host='cli', priority=10)
router.bind('volume', windows_volume,
            os_name='Windows', host='qt_gui', priority=10)
router.freeze()
volume = router.resolve('volume')
assert volume.status == 'unsupported'
```

Factories accept keyword-only `context`. They must return a provider, not
`None`. Registration and freezing never call factories or validate their
results. When resolve selects the fallback, it checks that the returned object
is a `FallbackProvider`; an ordinary provider is rejected with
`FeatureInitializationError` caused by `TypeError`. Normal matched bindings do
not have this marker requirement, even if they use the same factory callable.
Imports of optional native modules belong inside factory bodies; keep them as explicit imports so
PyInstaller can analyze them.

Fallbacks are not restricted to unsupported behavior. A pure-logic or simulated
feature can explicitly declare the contract; any status belongs to the feature,
not a new router-wide status system:

```python
from icontroller_core.environment import EnvContext, FallbackProvider
from icontroller_core.environment.router import EnvironmentRouter

class SimulatedVolume(FallbackProvider):
    status = 'simulated'

    def get_current_volume(self):
        return 42

def simulated_volume(*, context):
    return SimulatedVolume()

demo_router = EnvironmentRouter(EnvContext('UnknownOS', 'preview', 'source'))
demo_router.register('volume', fallback=simulated_volume)
demo = demo_router.freeze().resolve('volume')
assert demo.status == 'simulated' and demo.get_current_volume() == 42
```

The marker is a development contract, **not a sandbox**. Factories are trusted
code and have already run when their results are checked; a marker cannot stop
arbitrary factory side effects or make a malicious implementation safe. Authors
remain responsible for safe construction and feature operations.

Selectors use equality on OS/host/packaging. All specified conditions must
match. The highest priority wins; duplicate selectors are rejected regardless
of priority, and a highest-priority tie is an error. `freeze()` validates the
known context before publication. The fallback is used only if no binding
matches. Registration cannot change after freezing. Defaults are priority 10;
an intentional host specialization can use 20. Packaging normally belongs in
the resource resolver, not hardware feature selection.

## Current feature table

| Feature | CLI / Qt GUI | Preview or unmatched environment |
| --- | --- | --- |
| volume | Windows controller / Darwin controller | UnsupportedVolume |
| brightness | Windows controller | UnsupportedBrightness |
| input | DesktopInputController (`pyautogui`/`pyperclip`), shared across OSes | UnsupportedInput |
| resources | ResourceResolver, source or PyInstaller paths | UnsupportedResources |

Native bindings explicitly restrict the host to CLI/Qt GUI: a Windows preview
cannot accidentally select Windows hardware. Both Windows hosts use the same
brightness controller. Input uses the shared desktop provider on CLI and Qt GUI
for every OS, while preview and unmatched environments keep its unsupported
fallback. GUI overlay availability still depends on the existing registered
bridge; hardware-to-overlay fallback and mode cleanup remain inside that
controller, not the router.

## Failure and ownership

- Safe unsupported providers expose `status == 'unsupported'` and a `reason`.
  Their feature methods raise `FeatureNotSupported`; they do not fake success.
- Legacy `get_volume_controller()`, `get_brightness_controller()` and
  `get_input_controller()` translate only those explicit unsupported providers
  to the existing `None` + log behavior. Existing HTTP ignored-success
  responses remain unchanged.
- A selected factory failure raises `FeatureInitializationError` with feature,
  reason and original cause (`__cause__` as well). No other factory is tried.
  This also applies if the fallback itself raises or violates its result
  contract; neither case is an unmatched environment or an operation success.
  After a provider is returned, operation failures propagate normally rather
  than being reclassified as initialization failures. Temporary device or
  permission errors must not become permanent unsupported results in the router.
- Each resolve constructs a fresh provider; only factory selection is cached.
  Resolve and native calls must stay on their appropriate calling threads.
  The volume HTTP helper already performs both inside `asyncio.to_thread`.
  Never share COM endpoints across threads. Qt, overlay and Gamma retain their
  existing owners, locks and cleanup behavior. HTTP restart is not GUI exit.
- Registry reads are safe after freeze; build/register on the composition
  thread. The process accessor serializes initial configuration only.

## Resources and build mode

`PyInstallerContext` remains a compatibility facade. It never imports Qt to
identify a build. The two spec runtime hooks set `sys._icontroller_host` to
`cli` or `qt_gui`; an unmarked frozen process defaults to CLI. Invalid markers
are errors. CLI packaging excludes Qt and `icontroller_desktop`.

Resource paths do not depend on the current working directory. Source builds
use the module-relative `app/frontend/build`; frozen builds use
`_MEIPASS/app/frontend/build` (an explicit absolute `bundle_root` can also be
provided to ResourceResolver). Missing/invalid bundle roots raise an error.
`frontend_root()` checks for `index.html` and fails clearly if assets are
missing; `validate=False` only computes a path for tooling/tests. Config/log
write directories are not bundle resources and are unchanged.

## Extending

1. **New feature:** define its grouped interface (for example get/set), an
   explicit `FallbackProvider` (usually unsupported), implementation and tests;
   register it in bootstrap.
   Callers resolve the feature, not OS branches. A small pure-logic base class
   is optional, not a required global API superclass.
2. **New platform:** add explicit implementations and OS/host bindings for
   supported features. Leave other features on their declared fallback.
3. **GUI-specific behavior:** create Qt dependencies on the GUI thread and
   inject them through an explicit factory/closure or an existing bridge.
   Register an OS+host specialization only if implementation selection really
   differs; the shared brightness controller does not need separate providers for
   each host.

System information and other platform checks outside these four features still
use their own platform selection. Routing does not replace the Quart server,
HTTP API, COM/Gamma implementation or overlay threading model.

## Validation

From the repository root, run the routing unit tests with Python. They require
only the standard library:

```powershell
PYTHONPATH="$PWD/app/core:$PWD/app/core_ui" python -B -m unittest discover -s app/tests -t app -p test_environment_routing.py -v
```

On Windows, set `PYTHONPATH` to the same two directories separated by `;`.
With the normal dependencies installed, also run `python -B -m pytest app/tests`.
These tests do not substitute for Windows CLI/GUI frozen builds, actual COM/DDC/Gamma/Qt
operations, listener restart tests or macOS regression checks.
