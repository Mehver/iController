# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
import asyncio
from concurrent.futures import Future
from math import ceil
import secrets
from threading import Lock
from time import monotonic

QUEUE_TIMEOUT = 5
GRACE_SECONDS = 3


class Registration:
    """One listener, one invitation, at most one pending GUI transaction.

    A token stays accepted for a short grace period after its countdown reaches
    zero so a scan started at the last moment can still complete. Manual resets
    and failed/consumed registrations still revoke it immediately.
    """
    def __init__(self):
        self.lock = Lock()
        self.token = self.pending = None
        self.deadline = 0
        self.authority = None

    def _replace(self, active):
        if self.pending:
            self.pending[1].cancel()
            self.pending = None
        self.token = secrets.token_urlsafe(32) if active else None
        self.deadline = monotonic() + 60 if active else 0

    def reset(self, active=False, authority=None):
        with self.lock:
            self.authority = authority
            self._replace(active)

    async def submit(self, token, peer, authority=None):
        with self.lock:
            if (not self.token or self.pending or authority != self.authority or
                    monotonic() >= self.deadline + GRACE_SECONDS or
                    not secrets.compare_digest(token, self.token.encode())):
                return False
            result = Future()
            self.pending = peer, result
        # Future.cancel races atomically with set_running_or_notify_cancel.
        # Timing out the asyncio wrapper would also discard an in-flight save.
        timeout = asyncio.get_running_loop().call_later(QUEUE_TIMEOUT, result.cancel)
        try:
            return await asyncio.wrap_future(result)
        except asyncio.CancelledError:
            return False
        finally:
            timeout.cancel()

    def tick(self, save):
        # Only the GUI thread invokes save; expiry is checked again at commit.
        with self.lock:
            if self.token and monotonic() >= self.deadline + GRACE_SECONDS:
                self._replace(True)
            if self.pending:
                peer, result = self.pending
                self.pending = None
                if result.set_running_or_notify_cancel():
                    try:
                        save(peer)
                    except Exception:
                        result.set_result(False)
                        raise
                    self._replace(True)
                    result.set_result(True)
            return self.token, max(0, ceil(self.deadline - monotonic()))
