"""
src/messaging/dom_monitor.py

DOM element monitoring for new messages:
- Tracks unread count + newest conversation id to prevent repeats
- Finds "best candidate" conversation with unread indicator
"""

from __future__ import annotations

import logging
import re
from typing import Dict, Any, Optional, Sequence, Tuple

from playwright.async_api import Page

logger = logging.getLogger(__name__)


UNREAD_MARKERS: Sequence[str] = (
    ".unread",
    ".message-unread",
    '[data-testid="unread"]',
    ".badge",
    ".notification-dot",
    '[aria-label*="unread" i]',
)

CONVERSATION_ITEM_SELECTORS: Sequence[str] = (
    ".conversation",
    ".message-item",
    '[data-testid="conversation"]',
    '[data-testid="message-item"]',
)

CONVERSATION_UNREAD_SELECTORS: Sequence[str] = (
    ".conversation:has(.unread)",
    ".message-item:has(.unread)",
    '[data-testid="conversation"]:has([data-testid="unread"])',
)

PROFILE_ID_FROM_URL_RE = re.compile(r"/profile/([^/?#]+)", re.I)
CONVO_ID_FROM_URL_RE = re.compile(r"/messages/([^/?#]+)", re.I)


class DOMMonitor:
    def __init__(self, page: Page):
        self.page = page
        self.last_unread_count = 0
        self.last_conversation_key: Optional[str] = None

    async def check_for_new_messages(self) -> bool:
        """
        Returns True if unread indicators increased or new unread conversation appears.
        """
        try:
            current_unread = 0
            for sel in UNREAD_MARKERS:
                try:
                    current_unread += len(await self.page.query_selector_all(sel))
                except Exception:
                    continue

            if current_unread > self.last_unread_count:
                self.last_unread_count = current_unread
                logger.debug(f"[DOMMonitor] Unread increased: {current_unread}")
                return True

            convo = await self.get_new_conversation()
            if convo and convo.get("conversation_key") and convo["conversation_key"] != self.last_conversation_key:
                return True

            return False
        except Exception as e:
            logger.error(f"[DOMMonitor] Error checking DOM: {e}")
            return False

    async def get_new_conversation(self) -> Optional[Dict[str, Any]]:
        """
        Return the most likely unread conversation item:
        {
          "element": <ElementHandle>,
          "profile_id": "...",
          "conversation_id": "...",
          "conversation_key": "..."
        }
        """
        try:
            # Prefer explicit unread conversations
            for sel in CONVERSATION_UNREAD_SELECTORS:
                el = await self.page.query_selector(sel)
                if el:
                    info = await self._extract_conversation_info(el)
                    if info:
                        return info

            # fallback: any conversation item with a badge inside
            for item_sel in CONVERSATION_ITEM_SELECTORS:
                items = await self.page.query_selector_all(item_sel)
                for el in items[:30]:
                    try:
                        badge = await el.query_selector(", ".join(UNREAD_MARKERS))
                        if badge:
                            info = await self._extract_conversation_info(el)
                            if info:
                                return info
                    except Exception:
                        continue

            return None
        except Exception as e:
            logger.error(f"[DOMMonitor] Error getting new conversation: {e}")
            return None

    async def mark_processed(self, conversation_key: str) -> None:
        self.last_conversation_key = conversation_key

    async def _extract_conversation_info(self, element) -> Optional[Dict[str, Any]]:
        profile_id = None
        conversation_id = None

        try:
            profile_id = await element.get_attribute("data-profile-id")
            conversation_id = await element.get_attribute("data-conversation-id")
        except Exception:
            pass

        href = None
        try:
            link = await element.query_selector("a")
            if link:
                href = await link.get_attribute("href")
        except Exception:
            pass

        if href:
            m = PROFILE_ID_FROM_URL_RE.search(href)
            if m and not profile_id:
                profile_id = m.group(1)

            m2 = CONVO_ID_FROM_URL_RE.search(href)
            if m2 and not conversation_id:
                conversation_id = m2.group(1)

        # Build stable key so we don't process same convo repeatedly
        conversation_key = conversation_id or profile_id or "unknown"
        return {
            "element": element,
            "profile_id": profile_id or "unknown",
            "conversation_id": conversation_id,
            "conversation_key": conversation_key,
        }
