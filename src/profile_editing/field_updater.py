"""
src/profile_editing/field_updater.py

Production field updating:
- Per-field handler methods
- Multi-selector strategy
- Works with common UI patterns (textarea/input/select, chips/autocomplete)
- Save is separate (save_changes)
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from playwright.async_api import Page, TimeoutError as PWTimeoutError

logger = logging.getLogger(__name__)


def _as_list(v: Any) -> List[Any]:
    if v is None:
        return []
    if isinstance(v, list):
        return v
    return [v]


class FieldUpdater:
    """Handles updating individual profile fields"""

    def __init__(self, page: Page):
        self.page = page

    async def update_field(self, field: str, value: Any) -> bool:
        """
        Update a specific field in the profile.

        Returns True if we *attempted* and likely succeeded.
        """
        try:
            handlers = {
                "bio": self._update_bio,
                "about": self._update_bio,
                "description": self._update_bio,
                "age": self._update_age,
                "location": self._update_location,
                "city": self._update_location,
                "interests": self._update_interests,
                "photos": self._update_photos,
                "preferences": self._update_preferences,
                # add more fields as needed
            }

            handler = handlers.get(field)
            if not handler:
                logger.warning(f"[FieldUpdater] No handler for field: {field}")
                return False

            await handler(value)
            logger.info(f"[FieldUpdater] Updated field: {field}")
            return True

        except Exception as e:
            logger.error(f"[FieldUpdater] Error updating field={field}: {e}")
            return False

    # ----------------------------
    # Field-specific handlers
    # ----------------------------

    async def _update_bio(self, value: str) -> None:
        selectors = (
            'textarea[name*="bio" i]',
            'textarea[name*="about" i]',
            'textarea[aria-label*="bio" i]',
            '[data-testid="bio"] textarea',
            "textarea",
        )
        await self._fill_first(selectors, value, required=True)

    async def _update_age(self, value: int) -> None:
        selectors = (
            'input[name*="age" i]',
            'input[type="number"][name*="age" i]',
            'input[type="number"]',
        )
        await self._fill_first(selectors, str(value), required=True)

    async def _update_location(self, value: str) -> None:
        selectors = (
            'input[name*="location" i]',
            'input[name*="city" i]',
            'input[placeholder*="city" i]',
            'input[placeholder*="location" i]',
        )
        el = await self._fill_first(selectors, value, required=False)
        # Autocomplete: attempt to select first suggestion
        try:
            await self.page.wait_for_timeout(500)
            opt = await self.page.query_selector('[role="option"], .autocomplete-item, li[role="option"]')
            if opt:
                await opt.click()
        except Exception:
            pass
        if not el:
            # not required in all profiles
            logger.debug("[FieldUpdater] Location input not found (optional).")

    async def _update_interests(self, value: list) -> None:
        interests = [str(x) for x in _as_list(value) if x]
        if not interests:
            return

        # Strategy: remove existing "chips" if remove buttons exist
        remove_selectors = (
            '.interest-remove',
            '[data-testid="remove-interest"]',
            'button[aria-label*="remove" i]',
        )
        try:
            for sel in remove_selectors:
                btns = await self.page.query_selector_all(sel)
                for b in btns:
                    try:
                        await b.click()
                        await self.page.wait_for_timeout(200)
                    except Exception:
                        pass
        except Exception:
            pass

        # Strategy: find interest input, type, select option
        interest_input_selectors = (
            'input[placeholder*="interest" i]',
            'input[name*="interest" i]',
            '[data-testid*="interest" i] input',
        )
        inp = await self._wait_first(interest_input_selectors, required=False)
        if not inp:
            # fallback: click buttons with interest text
            for it in interests:
                await self._click_by_text(it)
            return

        for it in interests:
            try:
                await inp.fill("")
                await inp.type(it, delay=40)
                await self.page.wait_for_timeout(400)
                option = await self.page.query_selector(f'[role="option"]:has-text("{it}")')
                if option:
                    await option.click()
                else:
                    # sometimes pressing Enter works
                    await inp.press("Enter")
                await self.page.wait_for_timeout(250)
            except Exception:
                continue

    async def _update_photos(self, value: list) -> None:
        photos = [str(x) for x in _as_list(value) if x]
        if not photos:
            return
        file_input = await self._wait_first(('input[type="file"]',), required=False)
        if file_input:
            await file_input.set_input_files(photos)
            await self.page.wait_for_timeout(800)

    async def _update_preferences(self, value: dict) -> None:
        if not isinstance(value, dict) or not value:
            return
        for k, v in value.items():
            if v is None:
                continue
            selectors = (
                f'input[name="{k}"]',
                f'select[name="{k}"]',
                f'[data-testid="{k}"] input',
                f'[data-testid="{k}"] select',
            )
            el = await self._wait_first(selectors, required=False)
            if not el:
                continue
            try:
                tag = await el.evaluate("el => el.tagName")
                if tag and tag.upper() == "SELECT":
                    await el.select_option(str(v))
                else:
                    await el.fill(str(v))
                await self.page.wait_for_timeout(200)
            except Exception:
                continue

    # ----------------------------
    # Save
    # ----------------------------

    async def save_changes(self) -> bool:
        """Save all changes"""
        save_selectors = (
            'button:has-text("Save")',
            'button:has-text("Update")',
            '[data-testid="save"]',
            'button[type="submit"]',
        )

        btn = await self._wait_first(save_selectors, required=False)
        if not btn:
            logger.warning("[FieldUpdater] Save button not found (maybe autosave).")
            return False

        try:
            await btn.click()
        except Exception:
            try:
                await self.page.click(save_selectors[0])
            except Exception:
                return False

        # Wait for update to complete; SPAs may not do networkidle reliably
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=15000)
        except Exception:
            pass
        try:
            await self.page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass

        logger.info("[FieldUpdater] Changes saved")
        return True

    # ----------------------------
    # Internal helpers
    # ----------------------------

    async def _wait_first(self, selectors: Sequence[str], required: bool) -> Optional[Any]:
        last_err = None
        for sel in selectors:
            try:
                el = await self.page.wait_for_selector(sel, timeout=8000)
                if el:
                    return el
            except Exception as e:
                last_err = e
        if required and last_err:
            raise last_err
        return None

    async def _fill_first(self, selectors: Sequence[str], value: str, required: bool) -> Optional[Any]:
        el = await self._wait_first(selectors, required=required)
        if not el:
            return None
        try:
            await el.click()
        except Exception:
            pass
        await el.fill("")
        await el.type(str(value), delay=35)
        await self.page.wait_for_timeout(150)
        return el

    async def _click_by_text(self, text: str) -> bool:
        # best effort for chip/buttons
        candidates = [
            f'button:has-text("{text}")',
            f'div[role="button"]:has-text("{text}")',
            f'span:has-text("{text}")',
        ]
        for sel in candidates:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    await el.click()
                    await self.page.wait_for_timeout(200)
                    return True
            except Exception:
                continue
        return False
