"""
src/prospect_info/image_extractor.py

Production image extraction:
- Collects <img src>, <img srcset>
- Collects CSS background-image urls
- Normalizes duplicates
- Works with galleries that lazy-load after scrolling
"""

from __future__ import annotations

import logging
import re
from typing import List, Set, Optional
from urllib.parse import urljoin, urlparse

from playwright.async_api import Page

logger = logging.getLogger(__name__)


def _is_http(url: str) -> bool:
    try:
        p = urlparse(url)
        return p.scheme in ("http", "https")
    except Exception:
        return False


def _clean_url(u: str) -> str:
    return u.strip().strip('"').strip("'")


def _extract_from_srcset(srcset: str) -> List[str]:
    # srcset: "url1 1x, url2 2x" or "url 300w"
    urls = []
    for part in srcset.split(","):
        seg = part.strip().split(" ")
        if seg and seg[0]:
            urls.append(seg[0].strip())
    return urls


_BG_URL_RE = re.compile(r'url\(["\']?([^"\')]+)["\']?\)')


class ImageExtractor:
    def __init__(self, page: Page):
        self.page = page

    async def extract_images(self) -> List[str]:
        """
        Extract image URLs from current profile view.
        Best effort: scrolls a bit to trigger lazy load.
        """
        try:
            base_url = self.page.url
            found: Set[str] = set()

            # Scroll to trigger lazy-loading / carousel population
            await self._lazy_scroll()

            # 1) Normal <img>
            img_selectors = [
                'img',
                '.profile-image img',
                '.gallery img',
                '[data-testid*="image" i] img',
            ]
            for sel in img_selectors:
                for el in await self.page.query_selector_all(sel):
                    src = await el.get_attribute("src")
                    if src:
                        found.add(self._normalize(base_url, src))

                    srcset = await el.get_attribute("srcset")
                    if srcset:
                        for u in _extract_from_srcset(srcset):
                            found.add(self._normalize(base_url, u))

            # 2) Background images (style attr)
            bg_elements = await self.page.query_selector_all('[style*="background-image"]')
            for el in bg_elements:
                style = await el.get_attribute("style") or ""
                for m in _BG_URL_RE.finditer(style):
                    found.add(self._normalize(base_url, m.group(1)))

            # 3) Background images (computed style via JS)
            # Helpful if style not inline
            try:
                computed_urls = await self.page.evaluate(
                    """() => {
                        const urls = [];
                        const els = Array.from(document.querySelectorAll('*'));
                        for (const el of els) {
                          const bg = window.getComputedStyle(el).backgroundImage;
                          if (bg && bg.includes('url(')) urls.push(bg);
                        }
                        return urls;
                    }"""
                )
                for bg in computed_urls or []:
                    for m in _BG_URL_RE.finditer(bg):
                        found.add(self._normalize(base_url, m.group(1)))
            except Exception:
                pass

            # Filter empties and non-http if cannot resolve
            result = [u for u in found if u and _is_http(u)]
            logger.debug(f"[ImageExtractor] Extracted {len(result)} images")
            return result

        except Exception as e:
            logger.error(f"[ImageExtractor] Error extracting images: {e}")
            return []

    async def _lazy_scroll(self) -> None:
        try:
            await self.page.mouse.wheel(0, 900)
            await self.page.wait_for_timeout(500)
            await self.page.mouse.wheel(0, 900)
            await self.page.wait_for_timeout(500)
            await self.page.mouse.wheel(0, -900)
            await self.page.wait_for_timeout(300)
        except Exception:
            pass

    def _normalize(self, base: str, url: str) -> str:
        u = _clean_url(url)
        if not u:
            return ""
        # Handle protocol-relative //...
        if u.startswith("//"):
            u = "https:" + u
        # Resolve relative urls
        if not _is_http(u):
            try:
                u = urljoin(base, u)
            except Exception:
                return ""
        return u
