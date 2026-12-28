"""Centralized Laya Neural Agent Singleton for Career-Ops."""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger("career_ops.laya")

_GLOBAL_LAYA_AGENT: Optional[Any] = None
_LAYA_LOAD_ATTEMPTED: bool = False


def get_laya_agent() -> Optional[Any]:
    """Retrieve shared, cached Laya Agent instance for fast local inference."""
    global _GLOBAL_LAYA_AGENT, _LAYA_LOAD_ATTEMPTED
    if not _LAYA_LOAD_ATTEMPTED:
        _LAYA_LOAD_ATTEMPTED = True
        try:
            import laya
            _GLOBAL_LAYA_AGENT = laya.load("convaiinnovations/laya")
            logger.info("Laya agent successfully initialized in shared memory.")
        except Exception as exc:
            logger.warning(f"Laya agent unavailable: {exc}")
            _GLOBAL_LAYA_AGENT = None
    return _GLOBAL_LAYA_AGENT
