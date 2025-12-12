"""
src/profile_editing/edit_validators.py

Validation for profile edits:
- Check for error banners
- Check for success banner (if any)
- If no explicit banners, ensure we did update at least 1 field and page didn't show errors
"""

from __future__ import annotations

import logging
from typing import List, Sequence, Optional

from playwright.async_api import Page

logger = logging.getLogger(__name__)


ERROR_SELECTORS: Sequence[str] = (
    ".error",
    ".alert-danger",
    '[data-testid="error"]',
    '[role="alert"].error',
    'text=/error/i',
)

SUCCESS_SELECTORS: Sequence[str] = (
    ".alert-success",
    '[data-testid="success"]',
    'text=/saved/i',
    'text=/updated/i',
)


class EditValidator:
    """Validates profile edits"""

    async def validate_updates(self, page: Page, updated_fields: List[str]) -> bool:
        try:
            # If we updated nothing, fail fast
            if not updated_fields:
                logger.warning("[EditValidator] No fields were updated")
                return False

            # Check explicit errors
            for sel in ERROR_SELECTORS:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        txt = (await el.text_content()) or ""
                        logger.warning(f"[EditValidator] Error found: {txt.strip()}")
                        return False
                except Exception:
                    continue

            # If a success banner exists, great
            for sel in SUCCESS_SELECTORS:
                try:
                    el = await page.query_selector(sel)
                    if el:
                        return True
                except Exception:
                    continue

            # Otherwise: assume success if no errors found (common in SPAs)
            return True

        except Exception as e:
            logger.error(f"[EditValidator] Error validating updates: {e}")
            return False
