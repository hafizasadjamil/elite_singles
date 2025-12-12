"""
src/messaging/pixel_detector.py

Pixel diff detection:
- Optional (can be disabled)
- Initializes region after inbox is visible
- Uses md5 hash compare
"""

from __future__ import annotations

import hashlib
import logging
from typing import Optional, Tuple, List

from playwright.async_api import Page

logger = logging.getLogger(__name__)


class PixelDetector:
    def __init__(self, page: Page):
        self.page = page
        self.last_hash: Optional[str] = None
        self.monitor_regions: List[Tuple[int, int, int, int]] = []
        self.enabled: bool = True

    async def setup_monitoring_regions(self) -> None:
        """
        Identify inbox/message list area.
        """
        try:
            message_list = await self.page.query_selector('.message-list, [data-testid="message-list"], .conversations')
            if message_list:
                box = await message_list.bounding_box()
                if box:
                    self.monitor_regions = [(int(box["x"]), int(box["y"]), int(box["width"]), int(box["height"]))]
                    return
            # fallback small region top-left (bad but safe)
            self.monitor_regions = [(0, 0, 450, 700)]
        except Exception:
            self.monitor_regions = [(0, 0, 450, 700)]

    async def check_for_changes(self) -> bool:
        if not self.enabled:
            return False
        try:
            if not self.monitor_regions:
                await self.setup_monitoring_regions()

            clip = None
            if self.monitor_regions:
                x, y, w, h = self.monitor_regions[0]
                clip = {"x": x, "y": y, "width": w, "height": h}

            png = await self.page.screenshot(clip=clip)
            hsh = hashlib.md5(png).hexdigest()

            if self.last_hash is None:
                self.last_hash = hsh
                return False

            if hsh != self.last_hash:
                self.last_hash = hsh
                logger.debug("[PixelDetector] Pixel change detected")
                return True

            return False
        except Exception as e:
            logger.error(f"[PixelDetector] Error checking pixel changes: {e}")
            return False
