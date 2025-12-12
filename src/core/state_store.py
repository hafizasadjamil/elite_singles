"""
src/core/state_store.py

Simple in-memory state store (no DB needed right now).
Tracks:
- profile_id -> status (idle/creating/swiping/messaging/error)
- ban status
- last action
- session id
- arbitrary metadata
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


def _utc_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


@dataclass
class ProfileState:
    profile_id: str
    status: str = "idle"
    banned: bool = False
    ban_reason: Optional[str] = None
    last_action: Optional[str] = None
    last_action_ts: Optional[str] = None
    session_id: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    def touch(self, action: str) -> None:
        self.last_action = action
        self.last_action_ts = _utc_iso()


class StateStore:
    """
    Thread-safe (async) in-memory store.
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._profiles: Dict[str, ProfileState] = {}

    async def ensure_profile(self, profile_id: str) -> ProfileState:
        async with self._lock:
            st = self._profiles.get(profile_id)
            if st is None:
                st = ProfileState(profile_id=profile_id)
                self._profiles[profile_id] = st
            return st

    async def get(self, profile_id: str) -> Optional[ProfileState]:
        async with self._lock:
            return self._profiles.get(profile_id)

    async def set_status(self, profile_id: str, status: str, action: Optional[str] = None) -> ProfileState:
        async with self._lock:
            st = self._profiles.get(profile_id) or ProfileState(profile_id=profile_id)
            st.status = status
            if action:
                st.touch(action)
            self._profiles[profile_id] = st
            return st

    async def set_session(self, profile_id: str, session_id: str) -> ProfileState:
        async with self._lock:
            st = self._profiles.get(profile_id) or ProfileState(profile_id=profile_id)
            st.session_id = session_id
            self._profiles[profile_id] = st
            return st

    async def mark_banned(self, profile_id: str, reason: str) -> ProfileState:
        async with self._lock:
            st = self._profiles.get(profile_id) or ProfileState(profile_id=profile_id)
            st.banned = True
            st.ban_reason = reason
            st.touch("ban_detected")
            self._profiles[profile_id] = st
            return st

    async def update_meta(self, profile_id: str, **kwargs: Any) -> ProfileState:
        async with self._lock:
            st = self._profiles.get(profile_id) or ProfileState(profile_id=profile_id)
            st.meta.update(kwargs)
            self._profiles[profile_id] = st
            return st

    async def snapshot(self) -> Dict[str, Dict[str, Any]]:
        """
        Return serializable snapshot for debugging.
        """
        async with self._lock:
            out: Dict[str, Dict[str, Any]] = {}
            for pid, st in self._profiles.items():
                out[pid] = {
                    "profile_id": st.profile_id,
                    "status": st.status,
                    "banned": st.banned,
                    "ban_reason": st.ban_reason,
                    "last_action": st.last_action,
                    "last_action_ts": st.last_action_ts,
                    "session_id": st.session_id,
                    "meta": st.meta,
                }
            return out
