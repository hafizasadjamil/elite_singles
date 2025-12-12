"""
src/profile_editing/settings_navigator.py

Production navigation:
- Navigate to settings via multiple strategies
- No fake URLs
- Robust waits + retries
"""

from __future__ import annotations

import logging
from typing import Sequence, Optional

from playwright.async_api import Page, TimeoutError as PWTimeoutError

logger = logging.getLogger(__name__)


SETTINGS_SELECTORS: Sequence[str] = (
    'a[href*="settings"]',
    'a[href*="profile"]',
    'button:has-text("Settings")',
    'button:has-text("Profile")',
    '[data-testid="settings"]',
    '[data-testid="profile"]',
    '.settings-link',
)

DASHBOARD_SELECTORS: Sequence[str] = (
    'a[href*="discover"]',
    'a[href*="matches"]',
    'a[href*="dashboard"]',
    'button:has-text("Discover")',
    'button:has-text("Matches")',
    '[data-testid="dashboard"]',
    '[data-testid="discover"]',
    '.logo',
    '.home-link',
)

# Best-guess routes for EliteSingles (safe fallback only if currently on same domain)
FALLBACK_SETTINGS_PATHS = ("/settings", "/profile", "/account")
FALLBACK_DASHBOARD_PATHS = ("/discover", "/matches", "/dashboard")


class SettingsNavigator:
    """Handles navigation to and from settings"""

    def __init__(self, page: Page):
        self.page = page

    async def navigate_to_settings(self) -> None:
        """Navigate to profile settings page"""
        logger.info("[SettingsNavigator] Navigating to settings")

        # Strategy A: Click a settings/profile UI element
        clicked = await self._click_first_visible(SETTINGS_SELECTORS)
        if clicked:
            await self._wait_stable()
            return

        # Strategy B: same-domain fallback path navigation
        if await self._goto_same_domain_path(FALLBACK_SETTINGS_PATHS):
            await self._wait_stable()
            return

        raise RuntimeError("Could not navigate to settings: no selector matched and fallback path failed")

    async def return_to_dashboard(self) -> None:
        """Return to dashboard/swiping page"""
        logger.info("[SettingsNavigator] Returning to dashboard")

        clicked = await self._click_first_visible(DASHBOARD_SELECTORS)
        if clicked:
            await self._wait_stable()
            return

        if await self._goto_same_domain_path(FALLBACK_DASHBOARD_PATHS):
            await self._wait_stable()
            return

        # Don't throw hard here; sometimes the app keeps you in-place but still editable
        logger.warning("Could not confirm navigation back to dashboard via selectors or fallback paths")

    async def _wait_stable(self) -> None:
        # networkidle can hang on SPAs; use a combination
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        try:
            await self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass

    async def _click_first_visible(self, selectors: Sequence[str]) -> bool:
        for sel in selectors:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    # if it's detached/hidden, click may fail; handle safely
                    try:
                        await el.click(timeout=5000)
                        return True
                    except Exception:
                        continue
            except Exception:
                continue
        return False

    async def _goto_same_domain_path(self, paths: Sequence[str]) -> bool:
        """
        Only do direct navigation if current page has a domain we can reuse.
        Avoid hardcoding wrong domains (your old code did example.com / elite_singles.com) :contentReference[oaicite:4]{index=4}
        """
        try:
            current = self.page.url
            if not current.startswith("http"):
                return False
            # Build base = scheme://host
            parts = current.split("/", 3)
            if len(parts) < 3:
                return False
            base = "/".join(parts[:3])  # https://domain.com
            for p in paths:
                try:
                    await self.page.goto(base + p, wait_until="domcontentloaded", timeout=20000)
                    return True
                except PWTimeoutError:
                    continue
                except Exception:
                    continue
        except Exception:
            return False
        return False
