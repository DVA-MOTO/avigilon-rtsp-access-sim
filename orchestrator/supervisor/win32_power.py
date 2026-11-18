from __future__ import annotations

import ctypes
import logging
import sys

logger = logging.getLogger(__name__)

_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


def set_prevent_sleep(enabled: bool) -> bool:
    """
    Prevent Windows idle system sleep while streaming is active via
    kernel32.SetThreadExecutionState. Returns True on success.
    """
    if sys.platform != "win32":
        return False
    flags = (_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED) if enabled else _ES_CONTINUOUS
    prev = ctypes.windll.kernel32.SetThreadExecutionState(flags)  # type: ignore[attr-defined]
    if prev == 0:
        logger.warning("SetThreadExecutionState(0x%08X) returned 0", flags)
        return False
    return True
