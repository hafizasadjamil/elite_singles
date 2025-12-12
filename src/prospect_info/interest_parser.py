"""
src/prospect_info/interest_parser.py

Production interest parsing:
- Avoids generic spam selectors (your current span:has-text("") is too broad) :contentReference[oaicite:4]{index=4}
- Extracts chips/tags in known containers
- Deduplicates and filters junk
"""

from __future__ import annotations

import logging
import re
from typing import List, Set, Sequence, Optional

from playwright.async_api import Page

logger = logging.getLogger(__name__)


JUNK_RE = re.compile(r"^(?:\s*|more|less|edit|add|save|next)$", re.I)


class InterestParser:
    def __init__(self, page: Page):
        self.page = page

    async def parse_interests(self) -> List[str]:
        try:
            found: Set[str] = set()

            # Preferred containers first
            container_selectors: Sequence[str] = (
                ".interests",
                ".interests-list",
                '[data-testid*="interest" i]',
                ".tags",
                ".profile-interests",
            )

            # 1) Collect from containers
            for csel in container_selectors:
                containers = await self.page.query_selector_all(csel)
                for c in containers:
                    # chips/buttons/spans inside
                    for el in await c.query_selector_all("button, [role='button'], span, li, a"):
                        txt = ((await el.text_content()) or "").strip()
                        txt = self._clean(txt)
                        if txt:
                            found.add(txt)

            # 2) Fallback: known chip classes
            chip_selectors: Sequence[str] = (
                ".interest",
                ".tag",
                ".chip",
                '[data-testid="interest"]',
                '[data-testid*="tag" i]',
            )
            for sel in chip_selectors:
                for el in await self.page.query_selector_all(sel):
                    txt = ((await el.text_content()) or "").strip()
                    txt = self._clean(txt)
                    if txt:
                        found.add(txt)

            result = sorted(found)
            logger.debug(f"[InterestParser] Parsed {len(result)} interests")
            return result

        except Exception as e:
            logger.error(f"[InterestParser] Error parsing interests: {e}")
            return []

    def _clean(self, txt: str) -> str:
        t = " ".join(txt.split())
        if not t:
            return ""
        if len(t) > 40:  # interests are short; long text is likely noise
            return ""
        if JUNK_RE.match(t):
            return ""
        return t
