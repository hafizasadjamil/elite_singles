"""Main ProfileEditor class"""

import logging
from typing import Dict, Any
from playwright.async_api import Page
from core.database import Database
from .settings_navigator import SettingsNavigator
from .field_updater import FieldUpdater
from .edit_validators import EditValidator


logger = logging.getLogger(__name__)


class ProfileEditor:
    """Handles profile editing flow"""
    
    def __init__(self, page: Page, profile_data: Dict[str, Any], database: Database):
        """
        Initialize ProfileEditor
        
        Args:
            page: Playwright page instance
            profile_data: Updated profile data dictionary
            database: Database instance
        """
        self.page = page
        self.profile_data = profile_data
        self.database = database
        self.settings_navigator = SettingsNavigator(page)
        self.field_updater = FieldUpdater(page)
        self.validator = EditValidator()
    
    async def update_profile(self) -> bool:
        """
        Execute profile update flow
        
        Returns:
            True if successful, False otherwise
        """
        try:
            profile_id = self.profile_data.get('profile_id')
            logger.info(f"Starting profile update for profile_id: {profile_id}")
            
            # Navigate to settings
            await self.settings_navigator.navigate_to_settings()
            
            # Update fields based on profile_data
            updated_fields = []
            for field, value in self.profile_data.items():
                if field != 'profile_id' and value is not None:
                    success = await self.field_updater.update_field(field, value)
                    if success:
                        updated_fields.append(field)
            
            # Validate updates
            is_valid = await self.validator.validate_updates(self.page, updated_fields)
            
            if is_valid:
                # Save changes
                await self.field_updater.save_changes()
                
                # Return to swiping/dashboard
                await self.settings_navigator.return_to_dashboard()
                
                logger.info(f"Profile update completed successfully. Updated fields: {updated_fields}")
                return True
            else:
                logger.error("Profile update validation failed")
                return False
        
        except Exception as e:
            logger.error(f"Error during profile update: {e}")
            return False

"""
src/profile_editing/profile_editor.py

Production profile editing flow:
- Navigate to settings
- Update only fields we recognize and that are not None
- Save changes (if needed)
- Validate updates
- Return to dashboard
"""

# from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional

from playwright.async_api import Page

from core.database import Database
from .settings_navigator import SettingsNavigator
from .field_updater import FieldUpdater
from .edit_validators import EditValidator

logger = logging.getLogger(__name__)


class ProfileEditor:
    """Handles profile editing flow"""

    def __init__(self, page: Page, profile_data: Dict[str, Any], database: Optional[Database] = None):
        self.page = page
        self.profile_data = profile_data
        self.database = database
        self.settings_navigator = SettingsNavigator(page)
        self.field_updater = FieldUpdater(page)
        self.validator = EditValidator()

    async def update_profile(self) -> bool:
        """
        Execute profile update flow.
        """
        profile_id = self.profile_data.get("profile_id") or self.profile_data.get("profileId") or "unknown"
        try:
            logger.info(f"[ProfileEditor] Starting profile update profile_id={profile_id}")

            # Navigate to settings page
            await self.settings_navigator.navigate_to_settings()

            # Apply field updates
            updated_fields: List[str] = []
            for field, value in self.profile_data.items():
                if field in ("profile_id", "profileId") or value is None:
                    continue

                ok = await self.field_updater.update_field(field, value)
                if ok:
                    updated_fields.append(field)

            # Save changes (if app requires)
            await self.field_updater.save_changes()

            # Validate
            is_valid = await self.validator.validate_updates(self.page, updated_fields)
            if not is_valid:
                logger.error("[ProfileEditor] Validation failed")
                return False

            # Return to dashboard (best effort)
            await self.settings_navigator.return_to_dashboard()

            logger.info(f"[ProfileEditor] Profile updated OK. Fields: {updated_fields}")
            return True

        except Exception as e:
            logger.error(f"[ProfileEditor] Error during profile update: {e}")
            return False
