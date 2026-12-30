# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Process composition entrypoint; importing this package performs no detection."""

import threading

from .context import EnvContext, detect_environment
from .router import (
    FallbackProvider, FeatureInitializationError, FeatureNotSupported,
    RegistrationError, UnsupportedFeature,
)


_lock = threading.Lock()
_router = None


def get_environment_context():
    """Read facts without committing the default router (used by entry selection)."""
    with _lock:
        return _router.context if _router is not None else detect_environment()


def configure_environment(*, host):
    """Configure before native work; repeated identical entrypoint calls are safe."""
    from .bootstrap import build_environment_router
    global _router
    context = detect_environment(host=host)
    with _lock:
        if _router is not None:
            if _router.context != context:
                raise RegistrationError('Environment already configured; restart the process to change context.')
            return _router
        _router = build_environment_router(context)
        return _router


def get_environment_router():
    """Direct legacy imports default to CLI (or an explicit frozen host marker)."""
    from .bootstrap import build_environment_router
    global _router
    with _lock:
        if _router is None:
            _router = build_environment_router(detect_environment())
        return _router
