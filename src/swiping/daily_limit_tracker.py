"""
src/swiping/daily_limit_tracker.py

Production-friendly daily limit tracker.
Stores per-day counts in profile data if DB schema isn't ready.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Dict, Any, Optional

from core.database import Database

logger = logging.getLogger(__name__)


class DailyLimitTracker:
    def __init__(self, database: Database):
        self.database = database

    def _today_key(self) -> str:
        return datetime.now().date().isoformat()

    async def get_remaining_swipes(self, profile_id: str) -> int:
        try:
            profile = await self.database.get_profile(profile_id)
            if not profile:
                return 0

            data = profile.get("data", {}) or {}
            swipe_data: Dict[str, int] = data.get("swipe_data", {}) or {}
            today = self._today_key()

            today_count = int(swipe_data.get(today, 0))
            daily_limit = int(data.get("daily_swipe_limit", data.get("maxSwipesPerDay", 100)))

            return max(0, daily_limit - today_count)
        except Exception as e:
            logger.error(f"[DailyLimitTracker] get_remaining_swipes error: {e}")
            return 0

    async def decrement_swipes(self, profile_id: str, n: int = 1) -> None:
        try:
            profile = await self.database.get_profile(profile_id)
            if not profile:
                return

            data = profile.get("data", {}) or {}
            swipe_data: Dict[str, int] = data.get("swipe_data", {}) or {}
            today = self._today_key()

            swipe_data[today] = int(swipe_data.get(today, 0)) + int(n)
            data["swipe_data"] = swipe_data

            await self.database.save_profile(profile_id, data)
        except Exception as e:
            logger.error(f"[DailyLimitTracker] decrement_swipes error: {e}")
