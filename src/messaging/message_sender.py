"""
src/messaging/message_sender.py

Send messages:
- Optionally opens conversation by conversation_id (best effort)
- Human-like typing (delay not 0 to reduce bot flags)
- Multiple selectors for input + send
"""

from __future__ import annotations

import logging
from typing import Optional, Sequence

from playwright.async_api import Page

logger = logging.getLogger(__name__)


INPUT_SELECTORS: Sequence[str] = (
    'textarea[name="message"]',
    'input[name="message"]',
    '[data-testid="message-input"]',
    '.message-input textarea',
    '.message-input input',
    'textarea[placeholder*="message" i]',
)

SEND_SELECTORS: Sequence[str] = (
    'button:has-text("Send")',
    'button[type="submit"]',
    '[data-testid="send"]',
    '.send-button',
    'button[aria-label*="Send" i]',
)


class MessageSender:
    def __init__(self, page: Page):
        self.page = page

    async def open_conversation(self, conversation_id: str) -> bool:
        """
        Best-effort open conversation by id:
        - click item with data-conversation-id
        - or link containing the id
        """
        if not conversation_id:
            return False
        try:
            el = await self.page.query_selector(f'[data-conversation-id="{conversation_id}"]')
            if el:
                await el.click()
                await self.page.wait_for_timeout(600)
                return True
        except Exception:
            pass

        try:
            link = await self.page.query_selector(f'a[href*="{conversation_id}"]')
            if link:
                await link.click()
                await self.page.wait_for_timeout(600)
                return True
        except Exception:
            pass

        return False

    async def send_message(self, conversation_id: str, message_text: str) -> bool:
        try:
            # Try opening convo
            if conversation_id:
                await self.open_conversation(conversation_id)

            msg_input = await self._find_first(INPUT_SELECTORS)
            if not msg_input:
                logger.error("[MessageSender] Could not find message input")
                return False

            await msg_input.fill("")
            # Human-ish typing to avoid bot detection
            await msg_input.type(message_text, delay=25)

            btn = await self._find_first(SEND_SELECTORS)
            if btn:
                await btn.click()
            else:
                await msg_input.press("Enter")

            await self.page.wait_for_timeout(700)
            logger.debug(f"[MessageSender] Sent message: {message_text[:80]}...")
            return True

        except Exception as e:
            logger.error(f"[MessageSender] Error sending message: {e}")
            return False

    async def _find_first(self, selectors: Sequence[str]):
        for sel in selectors:
            try:
                el = await self.page.query_selector(sel)
                if el:
                    return el
            except Exception:
                continue
        return None
