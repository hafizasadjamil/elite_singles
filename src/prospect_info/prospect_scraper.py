"""
src/prospect_info/prospect_scraper.py

Production ProspectScraper:
- Scrapes images, interests, description
- Extracts basic info with robust parsing (age like "29 years")
- Allows optional navigation hook (open profile details) later
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Any, Optional, Sequence

from playwright.async_api import Page

from .image_extractor import ImageExtractor
from .interest_parser import InterestParser
from .description_parser import DescriptionParser

logger = logging.getLogger(__name__)


def _parse_int_from_text(txt: str) -> Optional[int]:
    if not txt:
        return None
    m = re.search(r"(\d{2})", txt)
    if m:
        try:
            return int(m.group(1))
        except Exception:
            return None
    return None


class ProspectScraper:
    def __init__(self, page: Page):
        self.page = page
        self.image_extractor = ImageExtractor(page)
        self.interest_parser = InterestParser(page)
        self.description_parser = DescriptionParser(page)

    async def scrape_profile(self, profile_id: str) -> Dict[str, Any]:
        try:
            logger.info(f"[ProspectScraper] Scraping prospect profile: {profile_id}")

            prospect_data: Dict[str, Any] = {
                "profile_id": profile_id,
                "images": [],
                "interests": [],
                "description": "",
                "basic_info": {},
            }

            # Make sure dynamic sections have a chance to load
            await self.page.wait_for_timeout(400)

            prospect_data["images"] = await self.image_extractor.extract_images()
            prospect_data["interests"] = await self.interest_parser.parse_interests()
            prospect_data["description"] = await self.description_parser.parse_description()
            prospect_data["basic_info"] = await self._extract_basic_info()

            logger.info(f"[ProspectScraper] Scrape complete profile_id={profile_id} images={len(prospect_data['images'])}")
            return prospect_data

        except Exception as e:
            logger.error(f"[ProspectScraper] Error scraping profile: {e}")
            return {}

    async def _extract_basic_info(self) -> Dict[str, Any]:
        """
        Extract basic profile information: age/location/gender/occupation (best effort).
        Your original assumed age was pure int :contentReference[oaicite:6]{index=6}.
        """
        info: Dict[str, Any] = {}

        try:
            # age
            for sel in (".age", '[data-testid="age"]', 'text=/\\b\\d{2}\\b/'):
                try:
                    el = await self.page.query_selector(sel)
                    if el:
                        t = ((await el.text_content()) or "").strip()
                        age = _parse_int_from_text(t)
                        if age:
                            info["age"] = age
                            break
                except Exception:
                    continue

            # location
            for sel in (".location", '[data-testid="location"]', ".profile-location"):
                try:
                    el = await self.page.query_selector(sel)
                    if el:
                        t = ((await el.text_content()) or "").strip()
                        if t:
                            info["location"] = " ".join(t.split())
                            break
                except Exception:
                    continue

            # gender
            for sel in (".gender", '[data-testid="gender"]'):
                try:
                    el = await self.page.query_selector(sel)
                    if el:
                        t = ((await el.text_content()) or "").strip()
                        if t:
                            info["gender"] = " ".join(t.split())
                            break
                except Exception:
                    continue

            # optional: job/education if present
            for key, selectors in (
                ("occupation", (".occupation", '[data-testid="occupation"]')),
                ("education", (".education", '[data-testid="education"]')),
            ):
                for sel in selectors:
                    try:
                        el = await self.page.query_selector(sel)
                        if el:
                            t = ((await el.text_content()) or "").strip()
                            if t:
                                info[key] = " ".join(t.split())
                                break
                    except Exception:
                        continue

        except Exception as e:
            logger.error(f"[ProspectScraper] Error extracting basic info: {e}")

        return info
