"""
src/core/ban_handler.py

Ban detection and automatic account recreation:
- Detect ban indicators on pages
- Capture screenshots and console logs
- Log ban details
- Trigger automatic account recreation
"""

from __future__ import annotations

import logging
import asyncio
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
from pathlib import Path

from playwright.async_api import Page

from .logger import get_logger, log_action, safe_screenshot

logger = get_logger(__name__)


class BanDetector:
    """Detects if account is banned"""

    # Common ban indicators
    BAN_URL_PATTERNS = [
        "banned",
        "suspended",
        "deactivated",
        "account-disabled",
        "violation",
        "terms-violation",
    ]

    BAN_TEXT_PATTERNS = [
        "account has been suspended",
        "account has been banned",
        "account has been deactivated",
        "violated our terms",
        "violation of our",
        "your account is no longer active",
        "access has been restricted",
        "permanently banned",
        "temporarily suspended",
    ]

    BAN_SELECTORS = [
        '.ban-notice',
        '.suspension-notice',
        '.account-disabled',
        '[data-testid="ban-message"]',
        '[data-testid="suspension-message"]',
    ]

    @classmethod
    async def is_banned(cls, page: Page) -> bool:
        """
        Check if the current page indicates the account is banned

        Returns:
            True if ban is detected
        """
        try:
            # Check URL for ban indicators
            url = page.url.lower()
            if any(pattern in url for pattern in cls.BAN_URL_PATTERNS):
                logger.warning(f"[BanDetector] Ban detected in URL: {page.url}")
                return True

            # Check for ban text on page
            page_content = await page.content()
            page_text = page_content.lower()

            if any(pattern in page_text for pattern in cls.BAN_TEXT_PATTERNS):
                logger.warning(f"[BanDetector] Ban detected in page text")
                return True

            # Check for ban notice elements
            for selector in cls.BAN_SELECTORS:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        logger.warning(f"[BanDetector] Ban detected via selector: {selector}")
                        return True
                except Exception:
                    continue

            # Check if unable to access key features (possible soft ban)
            # This could be expanded based on specific EliteSingles behavior
            return False

        except Exception as e:
            logger.error(f"[BanDetector] Error checking ban status: {e}")
            return False

    @classmethod
    async def capture_ban_details(cls, page: Page, profile_id: str) -> Dict[str, Any]:
        """
        Capture detailed information about the ban

        Returns:
            Dictionary with ban details
        """
        ban_details = {
            "profile_id": profile_id,
            "timestamp": datetime.utcnow().isoformat(),
            "url": page.url,
            "screenshot_path": "",
            "console_logs": [],
            "page_title": "",
            "page_text": "",
        }

        try:
            # Capture screenshot
            screenshot_path = await safe_screenshot(page, profile_id, "ban_detected")
            ban_details["screenshot_path"] = str(screenshot_path) if screenshot_path else ""

            # Capture page title
            try:
                ban_details["page_title"] = await page.title()
            except Exception:
                pass

            # Capture visible text
            try:
                page_content = await page.content()
                # Extract text (simplified)
                ban_details["page_text"] = page_content[:5000]  # Limit size
            except Exception:
                pass

            logger.info(f"[BanDetector] Captured ban details for profile_id={profile_id}")

        except Exception as e:
            logger.error(f"[BanDetector] Error capturing ban details: {e}")

        return ban_details


class BanHandler:
    """Handles ban detection and account recreation"""

    def __init__(self, on_ban_callback: Optional[Callable] = None):
        """
        Initialize BanHandler

        Args:
            on_ban_callback: Optional callback function to call when ban is detected
        """
        self.on_ban_callback = on_ban_callback
        self.ban_history: List[Dict[str, Any]] = []

    async def check_and_handle_ban(
        self,
        page: Page,
        profile_id: str,
        profile_data: Dict[str, Any],
        recreate: bool = True
    ) -> bool:
        """
        Check for ban and handle it

        Args:
            page: Playwright page
            profile_id: Profile ID
            profile_data: Original profile data for recreation
            recreate: Whether to automatically recreate account

        Returns:
            True if ban was detected and handled
        """
        is_banned = await BanDetector.is_banned(page)

        if not is_banned:
            return False

        logger.warning(f"[BanHandler] Ban detected for profile_id={profile_id}")

        # Capture ban details
        ban_details = await BanDetector.capture_ban_details(page, profile_id)
        self.ban_history.append(ban_details)

        # Log ban event
        log_action(profile_id, "ban_detected", ban_details)

        # Call callback if provided
        if self.on_ban_callback:
            try:
                result = self.on_ban_callback(profile_id, ban_details, profile_data)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(f"[BanHandler] Error in ban callback: {e}")

        # Trigger automatic recreation if enabled
        if recreate:
            logger.info(f"[BanHandler] Triggering automatic account recreation for profile_id={profile_id}")
            # Note: The actual recreation is triggered through the callback
            # The orchestrator will handle the recreation process
            return True

        return True

    def get_ban_history(self, profile_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get ban history

        Args:
            profile_id: Optional profile ID to filter by

        Returns:
            List of ban events
        """
        if profile_id:
            return [b for b in self.ban_history if b.get("profile_id") == profile_id]
        return self.ban_history

    def get_ban_count(self, profile_id: Optional[str] = None) -> int:
        """Get total number of bans"""
        return len(self.get_ban_history(profile_id))


class BanPreventionStrategy:
    """Strategies to prevent bans"""

    @staticmethod
    async def add_random_delays(page: Page, min_ms: int = 1000, max_ms: int = 3000) -> None:
        """Add random delays to simulate human behavior"""
        import random
        delay = random.randint(min_ms, max_ms)
        await page.wait_for_timeout(delay)

    @staticmethod
    async def simulate_human_navigation(page: Page) -> None:
        """Simulate human-like navigation patterns"""
        from .anti_detect import HumanBehavior

        # Random scrolling
        await HumanBehavior.random_scroll(page, max_scroll=2)

        # Simulate reading
        await HumanBehavior.simulate_reading(page, min_ms=1500, max_ms=4000)

        # Random mouse movement
        await HumanBehavior.random_mouse_movement(page)

    @staticmethod
    def should_take_break(action_count: int, threshold: int = 20) -> bool:
        """Determine if should take a break based on action count"""
        return action_count > 0 and action_count % threshold == 0

    @staticmethod
    async def take_break(min_minutes: int = 5, max_minutes: int = 15) -> None:
        """Take a break to avoid detection"""
        import random
        break_seconds = random.randint(min_minutes * 60, max_minutes * 60)
        logger.info(f"[BanPrevention] Taking break for {break_seconds // 60} minutes")
        await asyncio.sleep(break_seconds)
