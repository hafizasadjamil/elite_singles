"""
src/profile_creation/creation_steps.py

Step-by-step profile creation logic for EliteSingles (Web).
Production-ready patterns:
- Multiple selector strategies
- Robust waits (DOM-based) instead of blind sleeps
- Retry wrapper for flaky UI
- Human-like typing/click delays
- Designed to be updated by changing SELECTORS only
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import Dict, Any, List, Optional, Sequence, Tuple

from playwright.async_api import Page, TimeoutError as PWTimeoutError

logger = logging.getLogger(__name__)


# ----------------------------
# Centralized selectors (update here only)
# ----------------------------
SELECTORS: Dict[str, Sequence[str]] = {
    # landing / signup
    "landing_url": ("https://www.elitesingles.com/",),
    "signup_cta": (
        'a[href*="signup"]',
        'button:has-text("Sign up")',
        'button:has-text("Get started")',
        'a:has-text("Sign up")',
    ),

    # Signup fields (varies by region/version)
    "email": ('input[type="email"]', 'input[name*="email" i]', 'input[autocomplete="email"]'),
    "password": ('input[type="password"]', 'input[name*="pass" i]', 'input[autocomplete="new-password"]'),
    "first_name": ('input[name*="first" i]', 'input[autocomplete="given-name"]'),
    "last_name": ('input[name*="last" i]', 'input[autocomplete="family-name"]'),
    "birthdate": ('input[name*="birth" i]', 'input[placeholder*="Birth" i]'),
    "age": ('input[type="number"]', 'input[name*="age" i]'),
    "gender_male": ('input[type="radio"][value="male"]', 'button:has-text("Man")', 'button:has-text("Male")'),
    "gender_female": ('input[type="radio"][value="female"]', 'button:has-text("Woman")', 'button:has-text("Female")'),
    "interested_in_male": ('button:has-text("Men")', 'input[type="radio"][value="men"]'),
    "interested_in_female": ('button:has-text("Women")', 'input[type="radio"][value="women"]'),
    "terms_checkbox": ('input[type="checkbox"]', 'input[name*="terms" i]'),

    "location": (
        'input[name*="zip" i]',
        'input[name*="postal" i]',
        'input[name*="city" i]',
        'input[name*="location" i]',
    ),

    # Generic navigation buttons
    "continue_btn": (
        'button[type="submit"]',
        'button:has-text("Continue")',
        'button:has-text("Next")',
        'button:has-text("Save")',
        'button:has-text("Submit")',
    ),

    # Common optional steps
    "bio_textarea": ('textarea', 'textarea[name*="bio" i]', 'textarea[name*="about" i]'),

    # Photo upload (may be optional)
    "photo_input": ('input[type="file"]',),
    "photo_skip": ('button:has-text("Skip")', 'a:has-text("Skip")'),

    # Interests (chips/buttons)
    "interest_chip": ('button', 'div[role="button"]'),

    # Logged-in markers
    "logged_in_markers": (
        'a[href*="logout"]',
        'button:has-text("Logout")',
        'a[href*="settings"]',
        'nav',
    ),
}


# ----------------------------
# Tuning
# ----------------------------
@dataclass
class StepTuning:
    nav_timeout_ms: int = 45000
    element_timeout_ms: int = 12000
    action_retry_count: int = 3
    action_retry_wait_ms: int = 1000
    typing_delay_range: Tuple[int, int] = (35, 90)   # ms per char
    click_pause_range: Tuple[int, int] = (150, 450)  # ms
    between_steps_pause_range: Tuple[int, int] = (600, 1400)  # ms


# ----------------------------
# Helpers
# ----------------------------
def _pick_delay(r: Tuple[int, int]) -> int:
    return random.randint(r[0], r[1])


class CreationSteps:
    """
    Handles individual steps of profile creation.
    This class should be stable; only SELECTORS should change frequently.
    """

    def __init__(self, page: Page, tuning: Optional[StepTuning] = None):
        self.page = page
        self.tuning = tuning or StepTuning()

    async def navigate_to_signup(self) -> None:
        """
        Open landing and click signup if needed.
        """
        url = SELECTORS["landing_url"][0]
        logger.info(f"[CreationSteps] Navigating to landing: {url}")

        await self.page.goto(url, wait_until="domcontentloaded", timeout=self.tuning.nav_timeout_ms)
        await self._pause_between_steps()

        # Some versions land directly on signup, so clicking CTA is optional
        cta = await self._query_any(SELECTORS["signup_cta"])
        if cta:
            logger.info("[CreationSteps] Clicking signup CTA")
            await cta.click()
            await self._pause_between_steps()

    async def fill_basic_info(self, profile_data: Dict[str, Any]) -> None:
        """
        Fill signup form basic fields and submit.

        profile_data suggested keys:
        - email, password
        - first_name, last_name (or name)
        - age OR birthdate
        - gender ("male"/"female")
        - interested_in ("male"/"female")
        - location (zip/city)
        - acceptedConditions / terms
        """
        logger.info("[CreationSteps] Filling basic info")

        # Email / password are usually mandatory
        await self._fill_any(SELECTORS["email"], profile_data.get("email"))
        await self._fill_any(SELECTORS["password"], profile_data.get("password"))

        # Names (optional)
        full_name = profile_data.get("name")
        first_name = profile_data.get("first_name")
        last_name = profile_data.get("last_name")
        if full_name and (not first_name and not last_name):
            parts = str(full_name).strip().split()
            if parts:
                first_name = parts[0]
                last_name = " ".join(parts[1:]) if len(parts) > 1 else ""

        await self._fill_any(SELECTORS["first_name"], first_name)
        await self._fill_any(SELECTORS["last_name"], last_name)

        # Gender selection (if present)
        gender = (profile_data.get("gender") or "").lower()
        if gender in ("man", "male", "m"):
            await self._click_any(SELECTORS["gender_male"], optional=True)
        elif gender in ("woman", "female", "f"):
            await self._click_any(SELECTORS["gender_female"], optional=True)

        # Interested-in (if present)
        interested = (profile_data.get("interested_in") or profile_data.get("interestedIn") or "").lower()
        if interested in ("man", "male", "men"):
            await self._click_any(SELECTORS["interested_in_male"], optional=True)
        elif interested in ("woman", "female", "women"):
            await self._click_any(SELECTORS["interested_in_female"], optional=True)

        # Birthdate or age
        if profile_data.get("birthdate") or profile_data.get("birthDate"):
            await self._fill_any(SELECTORS["birthdate"], profile_data.get("birthdate") or profile_data.get("birthDate"))
        else:
            await self._fill_any(SELECTORS["age"], profile_data.get("age"))

        # Location
        await self._fill_any(SELECTORS["location"], profile_data.get("location"), optional=True)

        # Terms checkbox
        accepted = profile_data.get("acceptedConditions")
        if accepted is True:
            await self._check_terms_if_present()

        # Submit / continue
        await self._click_continue()

    async def complete_additional_steps(self, profile_data: Dict[str, Any]) -> None:
        """
        Complete additional profile steps.
        These are highly variable; we implement a robust "best-effort" approach:
        - fill bio if present
        - select interests if provided
        - skip optional photo upload if no photos
        - keep hitting Continue/Next for a few screens if they exist
        """
        logger.info("[CreationSteps] Completing additional steps (best-effort)")

        # Bio
        bio = profile_data.get("bio") or profile_data.get("about") or profile_data.get("description")
        if bio:
            await self._fill_any(SELECTORS["bio_textarea"], bio, optional=True)
            await self._pause_between_steps()
            await self._click_continue(optional=True)

        # Photos (optional)
        photos = profile_data.get("photos") or profile_data.get("photo_paths") or []
        if photos:
            await self.upload_photos(photos)
        else:
            # try skip button if present
            await self._click_any(SELECTORS["photo_skip"], optional=True)

        # Interests
        interests = profile_data.get("interests") or []
        if isinstance(interests, list) and interests:
            await self.select_interests(interests)
            await self._click_continue(optional=True)

        # Some flows require multiple "Next"
        # Do a bounded loop of attempts to progress
        for _ in range(5):
            if await self._is_logged_in_state():
                return
            progressed = await self._click_continue(optional=True)
            if not progressed:
                break
            await self._pause_between_steps()

    async def upload_photos(self, photos: List[str]) -> None:
        """
        Upload photos if the flow supports it. Expects filesystem paths.
        """
        logger.info("[CreationSteps] Uploading photos")
        file_input = await self._query_any(SELECTORS["photo_input"])
        if not file_input:
            logger.info("[CreationSteps] No file input found; trying to skip")
            await self._click_any(SELECTORS["photo_skip"], optional=True)
            return

        # Playwright set_input_files supports list
        try:
            await file_input.set_input_files(photos)
            await self._pause_between_steps()
            await self._click_continue(optional=True)
        except Exception as e:
            logger.warning(f"[CreationSteps] Photo upload failed: {e}")
            await self._click_any(SELECTORS["photo_skip"], optional=True)

    async def select_interests(self, interests: List[str]) -> None:
        """
        Select interests by clicking chips/buttons containing those texts.
        """
        logger.info("[CreationSteps] Selecting interests")
        for interest in interests:
            if not interest:
                continue
            # try direct text match button
            sel = f'button:has-text("{interest}")'
            try:
                btn = await self.page.query_selector(sel)
                if btn:
                    await btn.click()
                    await self.page.wait_for_timeout(_pick_delay(self.tuning.click_pause_range))
                    continue
            except Exception:
                pass

    async def navigate_to_dashboard(self) -> None:
        """
        After creation, do NOT hardcode a wrong domain.
        Instead, wait until URL indicates logged-in area.
        """
        logger.info("[CreationSteps] Waiting for dashboard/Discover/Matches")
        await self.page.wait_for_timeout(1500)

        # Wait for a URL change to a logged-in section or presence of logged-in markers
        for _ in range(10):
            if await self._is_logged_in_state():
                logger.info(f"[CreationSteps] Logged-in detected at URL: {self.page.url}")
                return
            await self.page.wait_for_timeout(1000)

        # If it didn't stabilize, we still return (validator will decide)
        logger.warning("[CreationSteps] Could not confirm dashboard state via markers")

    # ----------------------------
    # Internal robust operations
    # ----------------------------

    async def _pause_between_steps(self) -> None:
        await self.page.wait_for_timeout(_pick_delay(self.tuning.between_steps_pause_range))

    async def _query_any(self, selectors: Sequence[str]):
        for s in selectors:
            try:
                el = await self.page.query_selector(s)
                if el:
                    return el
            except Exception:
                continue
        return None

    async def _wait_any(self, selectors: Sequence[str], timeout_ms: Optional[int] = None):
        timeout = timeout_ms or self.tuning.element_timeout_ms
        last_err = None
        for s in selectors:
            try:
                el = await self.page.wait_for_selector(s, timeout=timeout)
                if el:
                    return el
            except Exception as e:
                last_err = e
                continue
        if last_err:
            raise last_err
        raise PWTimeoutError("No selector matched")

    async def _fill_any(self, selectors: Sequence[str], value: Any, optional: bool = False) -> bool:
        if value is None or value == "":
            return False

        for attempt in range(self.tuning.action_retry_count):
            try:
                el = await self._wait_any(selectors)
                # click then type with delay
                try:
                    await el.click()
                except Exception:
                    pass
                delay = _pick_delay(self.tuning.typing_delay_range)
                await el.fill("")  # clear
                await el.type(str(value), delay=delay)
                await self.page.wait_for_timeout(_pick_delay(self.tuning.click_pause_range))
                return True
            except Exception as e:
                logger.debug(f"[CreationSteps] fill attempt {attempt+1} failed: {e}")
                await self.page.wait_for_timeout(self.tuning.action_retry_wait_ms)

        if optional:
            return False
        raise PWTimeoutError(f"Unable to fill any selector for value={value}")

    async def _click_any(self, selectors: Sequence[str], optional: bool = False) -> bool:
        for attempt in range(self.tuning.action_retry_count):
            try:
                el = await self._wait_any(selectors)
                await el.click()
                await self.page.wait_for_timeout(_pick_delay(self.tuning.click_pause_range))
                return True
            except Exception as e:
                logger.debug(f"[CreationSteps] click attempt {attempt+1} failed: {e}")
                await self.page.wait_for_timeout(self.tuning.action_retry_wait_ms)
        if optional:
            return False
        raise PWTimeoutError("Unable to click any selector")

    async def _click_continue(self, optional: bool = False) -> bool:
        return await self._click_any(SELECTORS["continue_btn"], optional=optional)

    async def _check_terms_if_present(self) -> None:
        # Best effort: check if a checkbox exists and is unchecked.
        try:
            el = await self._query_any(SELECTORS["terms_checkbox"])
            if el:
                checked = await el.is_checked()
                if not checked:
                    await el.check()
                    await self.page.wait_for_timeout(_pick_delay(self.tuning.click_pause_range))
        except Exception:
            pass

    async def _is_logged_in_state(self) -> bool:
        url = (self.page.url or "").lower()
        if any(k in url for k in ("discover", "matches", "dashboard", "profile", "members")):
            return True

        # Also check DOM markers
        for s in SELECTORS["logged_in_markers"]:
            try:
                if await self.page.query_selector(s):
                    return True
            except Exception:
                continue
        return False
