# SPDX-License-Identifier: GPL-3.0-or-later
"""Async bridge to the existing transactional runtime; no public transport."""
import asyncio
from functools import partial

from .runtime_coordinator import reconcile


class Runtime:
    """Serialize executor work and drain it before unloading."""

    def __init__(self, hass, root):
        self._hass = hass
        self._root = root
        self._lock = asyncio.Lock()
        self._closed = False
        self._pending = None

    async def async_reconcile(self, profile, now, periods, zone, *, before_job=None, **kwargs):
        """Run blocking journal operations outside the event loop."""
        async with self._lock:
            if self._closed:
                raise RuntimeError("Runtime is closed")
            if self._pending is not None:
                await asyncio.shield(self._pending)
            if before_job is not None:
                await before_job()
            if self._closed:
                raise RuntimeError("Runtime is closed")
            job = partial(reconcile, self._root, profile, now, periods, zone, **kwargs)
            self._pending = self._hass.async_add_executor_job(job)
            try:
                return await asyncio.shield(self._pending)
            finally:
                if self._pending.done():
                    self._pending = None

    async def async_close(self):
        """Reject new work and wait for any in-flight durable transaction."""
        self._closed = True
        async with self._lock:
            if self._pending is not None:
                try:
                    await asyncio.shield(self._pending)
                finally:
                    if self._pending.done():
                        self._pending = None
