"""
src/messaging/message_scraper.py

Scrape message content from an open conversation thread.

Returns list of dicts:
{
  "id": optional str,
  "text": str,
  "direction": "incoming"|"outgoing"|"unknown",
  "timestamp_text": str,
  "unread": bool
}
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Dict, List, Sequence, Set

from playwright.async_api import Page

logger = logging.getLogger(__name__)


MESSAGE_SELECTORS: Sequence[str] = (
    '.message',
    '[data-testid="message"]',
    '.chat-message',
    '.message-bubble',
)


class MessageScraper:
    def __init__(self, page: Page):
        self.page = page

    async def scrape_messages(self) -> List[Dict[str, Any]]:
        """
        Scrape messages currently visible in the conversation.
        Deduplicates by message-id or content hash.
        """
        try:
            collected: List[Dict[str, Any]] = []
            seen: Set[str] = set()

            elements = []
            for sel in MESSAGE_SELECTORS:
                try:
                    els = await self.page.query_selector_all(sel)
                    if els:
                        elements = els
                        break
                except Exception:
                    continue

            for el in elements:
                msg = await self._extract_message_data(el)
                if not msg:
                    continue

                key = msg.get("id")
                if not key:
                    key = hashlib.md5(
                        (msg.get("text", "") + "|" + msg.get("timestamp_text", "")).encode("utf-8")
                    ).hexdigest()

                if key in seen:
                    continue
                seen.add(key)
                collected.append(msg)

            logger.debug("[MessageScraper] Scraped %s messages", len(collected))
            return collected

        except Exception as e:
            logger.error(f"[MessageScraper] Error scraping messages: {e}")
            return []

    async def _extract_message_data(self, element) -> Dict[str, Any]:
        try:
            text = ((await element.text_content()) or "").strip()

            classes = ((await element.get_attribute("class")) or "").lower()
            direction = "unknown"
            if "sent" in classes or "outgoing" in classes or "me" in classes:
                direction = "outgoing"
            elif "received" in classes or "incoming" in classes or "them" in classes:
                direction = "incoming"

            ts_text = ""
            ts_el = await element.query_selector('.timestamp, .time, [data-testid="timestamp"]')
            if ts_el:
                ts_text = ((await ts_el.text_content()) or "").strip()

            unread = False
            try:
                unread = (await element.query_selector('.unread, [data-testid="unread"]')) is not None
            except Exception:
                unread = False

            data_id = await element.get_attribute("data-message-id")

            return {
                "id": data_id,
                "text": text,
                "direction": direction,
                "timestamp_text": ts_text,
                "unread": unread,
            }
        except Exception as e:
            logger.error(f"[MessageScraper] Error extracting message: {e}")
            return {}
