"""
src/swiping/swipe_actions.py

Production swipe actions:
- Robust navigation to Discover/Matches and Messages
- Multi-selector extraction for current card info
- Multi-selector click for Like/Pass
- Human-like delays + stability waits
"""

from __future__ import annotations

import logging
import random
import re
from typing import Dict, Any, Optional, Sequence, Tuple

from playwright.async_api import Page, TimeoutError as PWTimeoutError

logger = logging.getLogger(__name__)


def _pick(r: Tuple[int, int]) -> int:
    return random.randint(r[0], r[1])


class SwipeActions:
    def __init__(self, page: Page):
        self.page = page

        # timing knobs
        self.click_pause = (150, 450)
        self.after_swipe_pause = (650, 1400)
        self.nav_timeout = 45000

    async def navigate_to_discover(self) -> None:
        """
        Navigate to the discover/swipe surface.
        We avoid hardcoding domains. We try:
          - click nav links/buttons if present
          - otherwise same-domain fallback paths
        """
        logger.info("[SwipeActions] Navigating to discover/swipe page")

        # Try UI navigation first
        if await self._click_first_visible((
            'a[href*="discover"]',
            'a[href*="matches"]',
            'button:has-text("Discover")',
            'button:has-text("Matches")',
            '[data-testid="discover"]',
            '[data-testid="matches"]',
        )):
            await self._wait_stable()
            return

        # Same-domain fallback
        if await self._goto_same_domain_path(("/discover", "/matches", "/dashboard")):
            await self._wait_stable()
            return

        # If already on something swipe-like, just continue
        logger.warning("[SwipeActions] Could not confirm discover navigation; continuing on current page")

    async def navigate_to_messages(self) -> None:
        """
        Navigate to messages inbox.
        """
        logger.info("[SwipeActions] Navigating to messages page")

        if await self._click_first_visible((
            'a[href*="messages"]',
            'button:has-text("Messages")',
            '[data-testid="messages"]',
        )):
            await self._wait_stable()
            return

        if await self._goto_same_domain_path(("/messages", "/inbox")):
            await self._wait_stable()
            return

        logger.warning("[SwipeActions] Could not confirm messages navigation")

    async def get_current_profile_info(self) -> Optional[Dict[str, Any]]:
        """
        Extract current profile information from the top card/profile panel.
        This is heuristic and will need selector tuning once you see the real DOM.
        """
        try:
            profile_info: Dict[str, Any] = {"interests": []}

            # Name (optional)
            name_el = await self._query_any((
                '[data-testid="profile-name"]',
                '.profile-name',
                'h1',
                'h2',
            ))
            if name_el:
                txt = (await name_el.text_content()) or ""
                txt = txt.strip()
                if txt:
                    profile_info["name"] = txt

            # Age (common patterns like "Anna, 29")
            age_el = await self._query_any((
                '[data-testid="age"]',
                '.profile-age',
                '.age',
                'span:has-text("years")',
            ))
            if age_el:
                age_text = ((await age_el.text_content()) or "").strip()
                m = re.search(r"(\d{2})", age_text)
                if m:
                    profile_info["age"] = int(m.group(1))
            else:
                # parse from name line if like "Name, 29"
                if "name" in profile_info:
                    m = re.search(r",\s*(\d{2})\b", profile_info["name"])
                    if m:
                        profile_info["age"] = int(m.group(1))

            # Distance (e.g. "5 km away" / "12 miles")
            dist_el = await self._query_any((
                '[data-testid="distance"]',
                '.profile-distance',
                'text=/km away|miles away/i',
            ))
            if dist_el:
                dtext = ((await dist_el.text_content()) or "")
                m = re.search(r"(\d+)", dtext)
                if m:
                    profile_info["distance"] = int(m.group(1))

            # Gender (often not shown; keep optional)
            gender_el = await self._query_any((
                '[data-testid="gender"]',
                '.profile-gender',
            ))
            if gender_el:
                g = ((await gender_el.text_content()) or "").strip().lower()
                if g:
                    profile_info["gender"] = g

            # Interests / tags
            tags = await self.page.query_selector_all(
                '.interest, [data-testid="interest"], .tag, [data-testid="tag"]'
            )
            for el in tags[:15]:
                try:
                    t = ((await el.text_content()) or "").strip()
                    if t:
                        profile_info["interests"].append(t)
                except Exception:
                    pass

            # If we couldn't extract anything meaningful, treat as None
            meaningful = any(k in profile_info for k in ("age", "distance", "name")) or bool(profile_info["interests"])
            return profile_info if meaningful else None

        except Exception as e:
            logger.error(f"[SwipeActions] Error extracting profile info: {e}")
            return None

    async def swipe_yes(self) -> None:
        """
        Perform Like/Yes.
        """
        yes_selectors: Sequence[str] = (
            'button:has-text("Like")',
            'button[aria-label*="Like" i]',
            '[data-testid="like"]',
            '.like-button',
            'button:has([class*="like" i])',
        )

        if await self._click_first_visible(yes_selectors):
            logger.debug("[SwipeActions] Swiped YES via button")
        else:
            # Keyboard fallback
            await self.page.keyboard.press("ArrowRight")
            logger.debug("[SwipeActions] Swiped YES via keyboard")

        await self.page.wait_for_timeout(_pick(self.after_swipe_pause))

    async def swipe_no(self) -> None:
        """
        Perform Pass/No.
        """
        no_selectors: Sequence[str] = (
            'button:has-text("Pass")',
            'button:has-text("No")',
            'button[aria-label*="Pass" i]',
            '[data-testid="pass"]',
            '.pass-button',
            'button:has([class*="pass" i])',
        )

        if await self._click_first_visible(no_selectors):
            logger.debug("[SwipeActions] Swiped NO via button")
        else:
            await self.page.keyboard.press("ArrowLeft")
            logger.debug("[SwipeActions] Swiped NO via keyboard")

        await self.page.wait_for_timeout(_pick(self.after_swipe_pause))

    async def check_for_match(self) -> bool:
        """
        Detect match modal/toast and close it if needed.
        """
        match_selectors: Sequence[str] = (
            '.match-modal',
            '[data-testid="match"]',
            '.match-notification',
            'text=/it\\s*\\’?s\\s*a\\s*match/i',
            'text=/you matched/i',
        )
        for sel in match_selectors:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    logger.info("[SwipeActions] Match detected!")
                    # close modal if close exists
                    close = await self._query_any((
                        '.close',
                        'button:has-text("Close")',
                        '[aria-label="Close"]',
                        '[data-testid="close"]',
                    ))
                    if close:
                        try:
                            await close.click()
                        except Exception:
                            pass
                    return True
            except Exception:
                continue
        return False

    # ----------------------------
    # internal helpers
    # ----------------------------

    async def _wait_stable(self) -> None:
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        try:
            await self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass

    async def _query_any(self, selectors: Sequence[str]):
        for s in selectors:
            try:
                el = await self.page.query_selector(s)
                if el:
                    return el
            except Exception:
                continue
        return None

    async def _click_first_visible(self, selectors: Sequence[str]) -> bool:
        for sel in selectors:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    try:
                        await el.click(timeout=5000)
                        await self.page.wait_for_timeout(_pick(self.click_pause))
                        return True
                    except Exception:
                        continue
            except Exception:
                continue
        return False

    async def _goto_same_domain_path(self, paths: Sequence[str]) -> bool:
        """
        Only navigate if we can reuse current domain (avoid wrong hardcoded domains).
        Your old code hardcoded example.com and elite_singles.com :contentReference[oaicite:4]{index=4}
        """
        try:
            current = self.page.url
            if not current.startswith("http"):
                return False
            parts = current.split("/", 3)
            if len(parts) < 3:
                return False
            base = "/".join(parts[:3])
            for p in paths:
                try:
                    await self.page.goto(base + p, wait_until="domcontentloaded", timeout=self.nav_timeout)
                    return True
                except PWTimeoutError:
                    continue
                except Exception:
                    continue
        except Exception:
            return False
        return False
