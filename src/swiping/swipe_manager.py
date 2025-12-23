"""
src/swiping/swipe_manager.py

Production SwipeManager:
- Navigate to discover
- Loop until daily limit or no profiles
- Extract current profile
- Decide yes/no via PreferenceMatcher
- Execute swipe + check match
- Update daily counter
"""

from __future__ import annotations

import logging
import random
from typing import Dict, Any, Optional

from playwright.async_api import Page

from core.database import Database
from prospect_info.prospect_scraper import ProspectScraper
from prospect_info.prospect_mapper import ProspectMapper
from .preference_matcher import PreferenceMatcher
from .swipe_actions import SwipeActions
from .daily_limit_tracker import DailyLimitTracker

logger = logging.getLogger(__name__)


class SwipeManager:
    def __init__(self, page: Page, preferences: Dict[str, Any], database: Database, outgoing_client=None):
        self.page = page
        self.preferences = preferences or {}
        self.database = database
        self.outgoing_client = outgoing_client  # WebSocket client for emitting events

        self.preference_matcher = PreferenceMatcher(self.preferences)
        self.swipe_actions = SwipeActions(page)
        self.limit_tracker = DailyLimitTracker(database)
        
        # Prospect scraping
        self.prospect_scraper = ProspectScraper(page)
        self.prospect_mapper = ProspectMapper()

        self.stats = {"total": 0, "yes": 0, "no": 0, "matches": 0}

        # pacing
        self.min_delay_ms = int(self.preferences.get("min_swipe_delay_ms", 900))
        self.max_delay_ms = int(self.preferences.get("max_swipe_delay_ms", 1800))

        # if site loads slowly, we allow a few retries to get a card
        self.max_empty_reads = int(self.preferences.get("max_empty_reads", 6))

    async def start_swiping(self, profile_id: str) -> None:
        self.stats = {"total": 0, "yes": 0, "no": 0, "matches": 0}

        try:
            logger.info(f"[SwipeManager] Starting swiping for profile_id: {profile_id}")

            await self.swipe_actions.navigate_to_discover()

            remaining = await self.limit_tracker.get_remaining_swipes(profile_id)
            logger.info("[SwipeManager] Remaining swipes for %s: %s", profile_id, remaining)

            if remaining <= 0:
                logger.info("[SwipeManager] Daily limit reached. Going to messages.")
                await self.swipe_actions.navigate_to_messages()
                return

            empty_reads = 0

            while remaining > 0:
                profile_info = await self.swipe_actions.get_current_profile_info()
                if not profile_info:
                    empty_reads += 1
                    logger.info("[SwipeManager] No profile card found (empty_reads=%s)", empty_reads)
                    if empty_reads >= self.max_empty_reads:
                        logger.info("[SwipeManager] Giving up: no more profiles/cards.")
                        break
                    await self.page.wait_for_timeout(1000)
                    continue

                empty_reads = 0
                self.stats["total"] += 1

                # decision
                should_yes = self.preference_matcher.should_swipe_yes(profile_info)

                if should_yes:
                    await self.swipe_actions.swipe_yes()
                    self.stats["yes"] += 1
                else:
                    await self.swipe_actions.swipe_no()
                    self.stats["no"] += 1

                # update limit in DB
                await self.limit_tracker.decrement_swipes(profile_id, n=1)
                remaining -= 1

                # match check
                if await self.swipe_actions.check_for_match():
                    self.stats["matches"] += 1
                    logger.info("[SwipeManager] Match detected for %s", profile_id)
                    
                    # Scrape matched profile and emit AddDatingAppPerson event
                    try:
                        await self._handle_match(profile_id, profile_info)
                    except Exception as e:
                        logger.error(f"[SwipeManager] Error handling match: {e}")
                    
                    # configurable behavior; default break on match
                    if self.preferences.get("stop_on_match", True):
                        break

                # human-like delay
                delay = random.randint(self.min_delay_ms, self.max_delay_ms)
                await self.page.wait_for_timeout(delay)

            if remaining <= 0:
                logger.info("[SwipeManager] Swipe limit exhausted; going to messages.")
                await self.swipe_actions.navigate_to_messages()

            logger.info(
                "[SwipeManager] Finished for %s: total=%s yes=%s no=%s matches=%s remaining=%s",
                profile_id,
                self.stats["total"],
                self.stats["yes"],
                self.stats["no"],
                self.stats["matches"],
                remaining,
            )

        except Exception as e:
            logger.error(f"[SwipeManager] Error during swiping for {profile_id}: {e}", exc_info=True)

    async def _handle_match(self, profile_id: str, profile_info: Dict[str, Any]) -> None:
        """
        Handle a match by scraping profile and emitting AddDatingAppPerson event

        Args:
            profile_id: Current profile ID
            profile_info: Basic profile info from swipe card
        """
        try:
            logger.info(f"[SwipeManager] Handling match for profile_id={profile_id}")
            
            # Create a unique match ID
            match_id = f"match_{profile_id}_{self.stats['matches']}"
            
            # Scrape full prospect profile if possible
            # Note: This assumes we can scrape from the current card or match modal
            full_prospect_data = await self.prospect_scraper.scrape_profile(match_id)
            
            # Merge basic info from card with scraped data
            if profile_info:
                full_prospect_data["basic_info"].update(profile_info)
            
            # Map to API format
            dating_app_person = self.prospect_mapper.to_dating_app_person(full_prospect_data)
            
            # Emit AddDatingAppPerson event if client is available
            if self.outgoing_client:
                payload = {
                    "datingAppPersons": [dating_app_person],
                    "clientId": profile_id,
                    "controlAppPersonId": profile_id,
                    "requestId": match_id,
                }
                await self.outgoing_client.add_dating_app_person(payload, testing=True)
                logger.info(f"[SwipeManager] Emitted AddDatingAppPerson event for match_id={match_id}")
            
        except Exception as e:
            logger.error(f"[SwipeManager] Error handling match: {e}", exc_info=True)
