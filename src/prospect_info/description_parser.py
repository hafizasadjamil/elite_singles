"""
src/prospect_info/description_parser.py

Production description parsing:
- Checks likely "About me" containers
- Falls back to long paragraphs but avoids site-wide boilerplate
"""

from __future__ import annotations

import logging
import re
from typing import Sequence, Optional

from playwright.async_api import Page

logger = logging.getLogger(__name__)


BOILERPLATE_RE = re.compile(
    r"(privacy|cookies|terms|copyright|all rights reserved|sign up|log in)",
    re.I
)


class DescriptionParser:
    def __init__(self, page: Page):
        self.page = page

    async def parse_description(self) -> str:
        try:
            selectors: Sequence[str] = (
                ".profile-description",
                ".about-me",
                ".bio",
                '[data-testid="description"]',
                '[data-testid*="about" i]',
                "section:has-text('About') p",
            )

            for sel in selectors:
                el = await self.page.query_selector(sel)
                if el:
                    txt = ((await el.text_content()) or "").strip()
                    txt = self._clean(txt)
                    if txt:
                        return txt

            # fallback: find a paragraph that looks like a bio
            paragraphs = await self.page.query_selector_all("p")
            for p in paragraphs:
                txt = ((await p.text_content()) or "").strip()
                txt = self._clean(txt)
                if txt and len(txt) > 60:
                    return txt

            return ""

        except Exception as e:
            logger.error(f"[DescriptionParser] Error parsing description: {e}")
            return ""

    def _clean(self, txt: str) -> str:
        t = " ".join(txt.split())
        if not t:
            return ""
        if BOILERPLATE_RE.search(t):
            return ""
        # overly huge blocks are usually page footer text dumps
        if len(t) > 2000:
            t = t[:2000].strip()
        return t
