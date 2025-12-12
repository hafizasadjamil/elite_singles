"""
src/core/logger.py

Unified logging utilities for production:

Features:
- Console logger (get_logger)
- Session-based JSONL action logs per profile_id
- Screenshot helper (safe, non-crashing)
- One session folder per profile runtime

Folder structure:
logs/
  <profile_id>/
    <session_id>/
      actions.jsonl
      screenshots/
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from playwright.async_api import Page

# -------------------------------------------------
# Helpers
# -------------------------------------------------

def _utc_ts() -> str:
    return datetime.utcnow().strftime("%Y%m%d_%H%M%S")


def _safe_name(s: str) -> str:
    return "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in s)[:120]


# -------------------------------------------------
# Console logger (used by main.py and modules)
# -------------------------------------------------

def get_logger(name: str) -> logging.Logger:
    """
    Standard console logger.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger.setLevel(getattr(logging, level, logging.INFO))

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    logger.addHandler(handler)
    logger.propagate = False
    return logger


# -------------------------------------------------
# Session Logger (JSONL + screenshots)
# -------------------------------------------------

class SessionLogger:
    """
    Manages session folders and structured logs.
    """

    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def session_dir(self, profile_id: str, session_id: Optional[str] = None) -> Path:
        pid = _safe_name(profile_id)
        sid = _safe_name(session_id or _utc_ts())

        d = self.base_dir / pid / sid
        d.mkdir(parents=True, exist_ok=True)
        (d / "screenshots").mkdir(parents=True, exist_ok=True)
        return d

    def actions_file(self, session_path: Path) -> Path:
        p = session_path / "actions.jsonl"
        if not p.exists():
            p.write_text("", encoding="utf-8")
        return p

    def log_action(
        self,
        session_path: Path,
        action: str,
        details: Optional[Dict[str, Any]] = None,
        level: str = "INFO",
        error: Optional[str] = None,
    ) -> None:
        record = {
            "ts": datetime.utcnow().isoformat() + "Z",
            "level": level,
            "action": action,
            "details": details or {},
        }
        if error:
            record["error"] = error

        with self.actions_file(session_path).open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    async def screenshot(
        self,
        session_path: Path,
        page: Page,
        name: str,
        full_page: bool = True,
    ) -> Path:
        ts = _utc_ts()
        filename = f"{ts}_{_safe_name(name)}.png"
        path = session_path / "screenshots" / filename
        await page.screenshot(path=str(path), full_page=full_page)
        return path


# -------------------------------------------------
# Global singleton + wrappers (used by main.py)
# -------------------------------------------------

_LOG_BASE = Path(os.getenv("LOG_DIR", "logs"))
_SESSION_LOGGER = SessionLogger(_LOG_BASE)

# active session per profile_id
_ACTIVE_SESSIONS: Dict[str, Path] = {}


def _get_session(profile_id: str) -> Path:
    if profile_id not in _ACTIVE_SESSIONS:
        _ACTIVE_SESSIONS[profile_id] = _SESSION_LOGGER.session_dir(profile_id)
    return _ACTIVE_SESSIONS[profile_id]


def log_action(profile_id: str, action: str, details: Optional[Dict[str, Any]] = None) -> None:
    """
    Public helper: write one action line for a profile.
    """
    session = _get_session(profile_id)
    _SESSION_LOGGER.log_action(session, action, details or {})


async def safe_screenshot(
    page: Page,
    profile_id: str,
    name: str,
    full_page: bool = True,
) -> Optional[str]:
    """
    Public helper: take screenshot safely.
    Never raises. Returns file path string if saved.
    """
    try:
        session = _get_session(profile_id)
        path = await _SESSION_LOGGER.screenshot(session, page, name, full_page)
        return str(path)
    except Exception:
        return None
