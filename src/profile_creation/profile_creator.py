"""
src/profile_creation/profile_creator.py

Production orchestrator for profile creation.
- Calls steps in order
- Checks obstacles between steps
- Validates success
- Updates database if available
"""

from __future__ import annotations

import logging
from typing import Dict, Any, Optional

from playwright.async_api import Page

from core.state_transfer import StateTransfer
from core.database import Database  # if your repo has it
from .creation_steps import CreationSteps, StepTuning
from .obstacle_handler import ObstacleHandler
from .validators import ProfileValidator

logger = logging.getLogger(__name__)


class ProfileCreator:
    def __init__(self, page: Page, profile_data: Dict[str, Any], database: Optional[Database] = None):
        self.page = page
        self.profile_data = profile_data
        self.database = database

        self.creation_steps = CreationSteps(page, tuning=StepTuning())
        self.validator = ProfileValidator()

        self.state_transfer = StateTransfer()
        self.obstacle_handler = ObstacleHandler(page, self.state_transfer)

    async def create_profile(self) -> bool:
        """
        Main profile creation pipeline.

        Returns:
            True if created + logged-in state detected
        """
        profile_id = str(self.profile_data.get("profile_id") or self.profile_data.get("profileId") or "unknown")

        try:
            logger.info(f"[ProfileCreator] Starting profile creation profile_id={profile_id}")
            await self._db_update(profile_id, status="creating", step="start")

            # STEP 1: Landing -> Signup
            await self.creation_steps.navigate_to_signup()
            await self.obstacle_handler.resolve_all_if_any(profile_id)

            # STEP 2: Fill basic info (email/password/etc.)
            await self.creation_steps.fill_basic_info(self.profile_data)
            await self.obstacle_handler.resolve_all_if_any(profile_id)

            # STEP 3: Additional steps (bio/photos/interests + bounded continues)
            await self.creation_steps.complete_additional_steps(self.profile_data)
            await self.obstacle_handler.resolve_all_if_any(profile_id)

            # STEP 4: Validation
            is_valid = await self.validator.validate_profile_created(self.page)
            await self._db_update(profile_id, status="created" if is_valid else "failed", step="validate")

            if not is_valid:
                logger.error(f"[ProfileCreator] Validation failed profile_id={profile_id} url={self.page.url}")
                return False

            # STEP 5: Navigate/wait for dashboard readiness
            await self.creation_steps.navigate_to_dashboard()
            logger.info(f"[ProfileCreator] Profile creation completed successfully profile_id={profile_id}")
            await self._db_update(profile_id, status="ready", step="done")
            return True

        except Exception as e:
            logger.exception(f"[ProfileCreator] Error during profile creation profile_id={profile_id}: {e}")
            await self._db_update(profile_id, status="error", step="exception", error=str(e))
            return False

    async def _db_update(self, profile_id: str, **fields: Any) -> None:
        """
        Calls into your Database if it has compatible methods.
        This avoids crashing if DB is not wired yet.
        """
        if not self.database:
            return

        # Try common method names safely
        for method_name in ("update_profile_status", "set_profile_status", "log_profile_event"):
            method = getattr(self.database, method_name, None)
            if method and callable(method):
                try:
                    res = method(profile_id, fields)
                    if hasattr(res, "__await__"):
                        await res
                    return
                except Exception:
                    continue
