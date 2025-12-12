"""
src/profile_creation/validators.py

Validates whether profile creation succeeded.
Production validation must be more than "dashboard in URL".
We check:
- URL patterns for logged-in sections
- Presence of logged-in DOM markers
- Absence of signup form markers
"""

from __future__ import annotations

import logging
from typing import Sequence

from playwright.async_api import Page

logger = logging.getLogger(__name__)


LOGGED_IN_URL_KEYWORDS = ("discover", "matches", "dashboard", "members", "profile", "settings")
SIGNUP_URL_KEYWORDS = ("signup", "register", "join")


LOGGED_IN_DOM_MARKERS: Sequence[str] = (
    'a[href*="logout"]',
    'button:has-text("Logout")',
    'a[href*="settings"]',
    'nav',
)

SIGNUP_DOM_MARKERS: Sequence[str] = (
    'input[type="email"]',
    'input[type="password"]',
)


class ProfileValidator:
    async def validate_profile_created(self, page: Page) -> bool:
        """
        True = likely logged-in / account created.
        """
        try:
            url = (page.url or "").lower()

            if any(k in url for k in LOGGED_IN_URL_KEYWORDS):
                return True

            # If still on obvious signup pages, fail
            if any(k in url for k in SIGNUP_URL_KEYWORDS):
                return False

            # DOM markers
            for s in LOGGED_IN_DOM_MARKERS:
                try:
                    if await page.query_selector(s):
                        return True
                except Exception:
                    continue

            # If signup markers still present strongly suggests we're not done
            signup_hits = 0
            for s in SIGNUP_DOM_MARKERS:
                try:
                    if await page.query_selector(s):
                        signup_hits += 1
                except Exception:
                    continue

            if signup_hits >= 2:
                return False

            return False
        except Exception as e:
            logger.error(f"[ProfileValidator] validate_profile_created error: {e}")
            return False

    async def validate_on_dashboard(self, page: Page) -> bool:
        """
        We treat dashboard/matches/discover all as acceptable.
        """
        try:
            url = (page.url or "").lower()
            return any(k in url for k in ("discover", "matches", "dashboard"))
        except Exception:
            return False
