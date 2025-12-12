import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import asyncio
import logging
from typing import Any, Dict, List

from playwright.async_api import async_playwright

from src.profile_creation.profile_creator import ProfileCreator
from src.profile_editing.profile_editor import ProfileEditor
from src.swiping.swipe_manager import SwipeManager
from src.messaging.message_sender import MessageSender

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FakeDatabase:
    """Minimal stub just for demo logging."""

    async def save_profile(self, profile_id: str, data: Dict[str, Any]):
        logger.info("[DB] save_profile %s -> %s", profile_id, list(data.keys()))

    async def get_profile(self, profile_id: str) -> Dict[str, Any]:
        logger.info("[DB] get_profile %s", profile_id)
        # simple stub structure compatible with DailyLimitTracker
        return {"id": profile_id, "data": {"swipe_data": {}}}


class AutomationAgent:
    """Simulated agent that handles backend-style commands."""

    def __init__(self, page, database):
        self.page = page
        self.database = database

    async def handle_create_account(self, payload: Dict[str, Any]):
        logger.info("== createAccount command received ==")
        creator = ProfileCreator(self.page, payload, self.database)
        await creator.create_profile()

    async def handle_set_profile(self, payload: Dict[str, Any]):
        logger.info("== setProfile command received ==")
        editor = ProfileEditor(self.page, payload, self.database)
        await editor.update_profile()

    async def handle_start_swiping(self, payload: Dict[str, Any]):
        logger.info("== startSwiping command received ==")
        preferences = payload.get("preferences", {})
        manager = SwipeManager(self.page, preferences, self.database)
        await manager.start_swiping(payload.get("profile_id", "demo-profile"))

    async def handle_send_message(self, payload: Dict[str, Any]):
        logger.info("== sendMessage command received ==")
        sender = MessageSender(self.page)
        await sender.send_message(
            payload.get("profile_id", "demo-1"),
            payload["text"],
        )

    async def run_demo(self):
        """
        Simulate receiving a sequence of commands like the real WebSocket API.
        """
        demo_commands: List[Dict[str, Any]] = [
            {"type": "createAccount", "payload": {"profile_id": "demo-1", "email": "demo@example.com"}},
            {"type": "setProfile", "payload": {"profile_id": "demo-1", "bio": "Automation test bio"}},
            {
                "type": "startSwiping",
                "payload": {
                    "profile_id": "demo-1",
                    "preferences": {
                        "age_range": (25, 35),
                        "max_distance": 50,
                        "gender_preference": ["female"],
                        "interests": ["music", "travel"],
                    },
                },
            },
            {"type": "sendMessage", "payload": {"profile_id": "demo-1", "text": "Hi, nice to meet you!"}},
        ]

        for cmd in demo_commands:
            t = cmd["type"]
            payload = cmd["payload"]
            if t == "createAccount":
                await self.handle_create_account(payload)
            elif t == "setProfile":
                await self.handle_set_profile(payload)
            elif t == "startSwiping":
                await self.handle_start_swiping(payload)
            elif t == "sendMessage":
                await self.handle_send_message(payload)
            else:
                logger.warning("Unknown command: %s", t)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        # For now just open a neutral page; later this becomes EliteSingles
        await page.goto("https://example.com", wait_until="networkidle")

        db = FakeDatabase()
        agent = AutomationAgent(page, db)
        await agent.run_demo()

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
