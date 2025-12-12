"""
src/profile_creation/obstacle_handler.py

Detects and handles obstacles:
- CAPTCHA frames
- "unusual activity" / access blocked pages
- email/phone verification screens
- generic bot detection screens

When an obstacle is found, we delegate to StateTransfer so a human can solve it
(headful browser / remote stream / etc.).
"""

from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional

from playwright.async_api import Page

from core.state_transfer import StateTransfer

logger = logging.getLogger(__name__)


class ObstacleHandler:
    def __init__(self, page: Page, state_transfer: StateTransfer):
        self.page = page
        self.state_transfer = state_transfer

    async def check_for_obstacles(self) -> List[Dict[str, Any]]:
        """
        Returns a list of obstacles. Each obstacle is a dict:
          {"type": "...", "details": {...}}
        """
        obstacles: List[Dict[str, Any]] = []

        # 1) CAPTCHA (common patterns)
        captcha_selectors = [
            'iframe[src*="captcha"]',
            'iframe[title*="captcha" i]',
            'div[class*="captcha" i]',
            'text=/captcha/i',
        ]
        if await self._any_selector_exists(captcha_selectors):
            obstacles.append({"type": "captcha", "details": {"reason": "captcha_selector_detected"}})

        # 2) Access blocked / unusual activity (text-based)
        try:
            body_text = (await self.page.inner_text("body"))[:5000].lower()
            block_phrases = [
                "access blocked",
                "unusual activity",
                "automated",
                "bot activity",
                "verify you are human",
                "suspicious",
            ]
            if any(p in body_text for p in block_phrases):
                obstacles.append({"type": "access_blocked", "details": {"phrases": [p for p in block_phrases if p in body_text]}})
        except Exception:
            pass

        # 3) Verification / challenge flows
        verify_selectors = [
            'text=/verification/i',
            'text=/verify/i',
            'input[name*="code" i]',
            'input[autocomplete="one-time-code"]',
        ]
        if await self._any_selector_exists(verify_selectors):
            obstacles.append({"type": "verification", "details": {"reason": "verification_ui_detected"}})

        return obstacles

    async def handle_obstacle(self, profile_id: str, obstacle: Dict[str, Any]) -> None:
        """
        Delegates obstacle resolution to state transfer (human solve).
        """
        obstacle_type = obstacle.get("type") or "unknown"
        details = obstacle.get("details", {}) or {}
        logger.warning(f"[ObstacleHandler] Handling obstacle={obstacle_type} profile_id={profile_id}")

        await self.state_transfer.handle_obstacle(
            page=self.page,
            profile_id=profile_id,
            obstacle_type=obstacle_type,
            details=details,
        )

    async def resolve_all_if_any(self, profile_id: str) -> None:
        """
        Convenience: check + handle all obstacles found.
        """
        obstacles = await self.check_for_obstacles()
        for ob in obstacles:
            await self.handle_obstacle(profile_id, ob)

    async def _any_selector_exists(self, selectors: List[str]) -> bool:
        for s in selectors:
            try:
                el = await self.page.query_selector(s)
                if el:
                    return True
            except Exception:
                continue
        return False
