"""
src/core/captcha_handler.py

CAPTCHA and human verification test detection:
- Detect CAPTCHA challenges
- Detect human verification tests (video gesture tests, etc.)
- Pause automation
- Enable video streaming for human intervention
- Resume automation after resolution
"""

from __future__ import annotations

import logging
import asyncio
from typing import Dict, Any, Optional, Callable
from datetime import datetime
from enum import Enum

from playwright.async_api import Page

from .logger import get_logger, log_action, safe_screenshot

logger = get_logger(__name__)


class ObstacleType(Enum):
    """Types of obstacles that require human intervention"""
    CAPTCHA = "captcha"
    RECAPTCHA = "recaptcha"
    HCAPTCHA = "hcaptcha"
    VIDEO_VERIFICATION = "video_verification"
    PHONE_VERIFICATION = "phone_verification"
    EMAIL_VERIFICATION = "email_verification"
    IMAGE_VERIFICATION = "image_verification"
    UNKNOWN = "unknown"


class CaptchaDetector:
    """Detects CAPTCHA and verification challenges"""

    # CAPTCHA detection patterns
    CAPTCHA_SELECTORS = [
        'iframe[src*="recaptcha"]',
        'iframe[src*="hcaptcha"]',
        'iframe[src*="captcha"]',
        '[class*="captcha"]',
        '[id*="captcha"]',
        '[data-testid*="captcha"]',
        '.g-recaptcha',
        '.h-captcha',
    ]

    VERIFICATION_TEXT_PATTERNS = [
        "verify you're human",
        "verify you are human",
        "complete the captcha",
        "solve the captcha",
        "prove you're not a robot",
        "security check",
        "verification required",
        "verify your identity",
        "phone verification",
        "email verification",
        "verify your account",
    ]

    VIDEO_VERIFICATION_PATTERNS = [
        "video verification",
        "record a video",
        "camera verification",
        "take a selfie video",
        "gesture verification",
    ]

    @classmethod
    async def detect_obstacle(cls, page: Page) -> Optional[ObstacleType]:
        """
        Detect if there's a CAPTCHA or verification obstacle

        Returns:
            ObstacleType if obstacle detected, None otherwise
        """
        try:
            # Check for CAPTCHA iframes/elements
            for selector in cls.CAPTCHA_SELECTORS:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        if "recaptcha" in selector.lower():
                            logger.warning("[CaptchaDetector] reCAPTCHA detected")
                            return ObstacleType.RECAPTCHA
                        elif "hcaptcha" in selector.lower():
                            logger.warning("[CaptchaDetector] hCAPTCHA detected")
                            return ObstacleType.HCAPTCHA
                        else:
                            logger.warning("[CaptchaDetector] Generic CAPTCHA detected")
                            return ObstacleType.CAPTCHA
                except Exception:
                    continue

            # Check page content for verification text
            page_content = await page.content()
            page_text = page_content.lower()

            # Check for video verification
            for pattern in cls.VIDEO_VERIFICATION_PATTERNS:
                if pattern in page_text:
                    logger.warning("[CaptchaDetector] Video verification detected")
                    return ObstacleType.VIDEO_VERIFICATION

            # Check for other verification types
            for pattern in cls.VERIFICATION_TEXT_PATTERNS:
                if pattern in page_text:
                    logger.warning("[CaptchaDetector] Verification challenge detected")
                    
                    # Determine specific type
                    if "phone" in page_text:
                        return ObstacleType.PHONE_VERIFICATION
                    elif "email" in page_text:
                        return ObstacleType.EMAIL_VERIFICATION
                    elif "image" in page_text or "picture" in page_text:
                        return ObstacleType.IMAGE_VERIFICATION
                    else:
                        return ObstacleType.UNKNOWN

            return None

        except Exception as e:
            logger.error(f"[CaptchaDetector] Error detecting obstacle: {e}")
            return None


class VideoStreamManager:
    """Manages video streaming for human intervention"""

    def __init__(self):
        self.active_streams: Dict[str, Dict[str, Any]] = {}

    async def start_stream(self, profile_id: str, page: Page) -> Dict[str, Any]:
        """
        Start video streaming for a profile

        Args:
            profile_id: Profile ID
            page: Playwright page to stream

        Returns:
            Streaming information
        """
        try:
            # Capture screenshot as placeholder
            screenshot_path = await safe_screenshot(page, profile_id, "streaming_start")

            stream_info = {
                "profile_id": profile_id,
                "started_at": datetime.utcnow().isoformat(),
                "url": page.url,
                "screenshot_path": str(screenshot_path) if screenshot_path else "",
                "status": "active",
            }

            self.active_streams[profile_id] = stream_info
            logger.info(f"[VideoStream] Started stream for profile_id={profile_id}")

            return stream_info

        except Exception as e:
            logger.error(f"[VideoStream] Error starting stream: {e}")
            return {}

    async def stop_stream(self, profile_id: str) -> None:
        """Stop video streaming for a profile"""
        if profile_id in self.active_streams:
            self.active_streams[profile_id]["status"] = "stopped"
            self.active_streams[profile_id]["stopped_at"] = datetime.utcnow().isoformat()
            logger.info(f"[VideoStream] Stopped stream for profile_id={profile_id}")

    def get_stream_info(self, profile_id: str) -> Optional[Dict[str, Any]]:
        """Get streaming information for a profile"""
        return self.active_streams.get(profile_id)

    def is_streaming(self, profile_id: str) -> bool:
        """Check if streaming is active for a profile"""
        stream = self.active_streams.get(profile_id)
        return stream is not None and stream.get("status") == "active"


class CaptchaHandler:
    """Handles CAPTCHA and verification challenges"""

    def __init__(
        self,
        on_obstacle_callback: Optional[Callable] = None,
        video_stream_manager: Optional[VideoStreamManager] = None
    ):
        """
        Initialize CaptchaHandler

        Args:
            on_obstacle_callback: Callback when obstacle is detected
            video_stream_manager: Video stream manager instance
        """
        self.on_obstacle_callback = on_obstacle_callback
        self.video_stream_manager = video_stream_manager or VideoStreamManager()
        self.obstacle_history: List[Dict[str, Any]] = []

    async def check_and_handle_obstacle(
        self,
        page: Page,
        profile_id: str,
        auto_pause: bool = True
    ) -> Optional[ObstacleType]:
        """
        Check for obstacles and handle them

        Args:
            page: Playwright page
            profile_id: Profile ID
            auto_pause: Whether to automatically pause and wait for resolution

        Returns:
            ObstacleType if detected, None otherwise
        """
        obstacle_type = await CaptchaDetector.detect_obstacle(page)

        if not obstacle_type:
            return None

        logger.warning(f"[CaptchaHandler] Obstacle detected: {obstacle_type.value} for profile_id={profile_id}")

        # Capture obstacle details
        obstacle_details = await self._capture_obstacle_details(page, profile_id, obstacle_type)
        self.obstacle_history.append(obstacle_details)

        # Log obstacle event
        log_action(profile_id, f"obstacle_detected_{obstacle_type.value}", obstacle_details)

        # Start video streaming
        stream_info = await self.video_stream_manager.start_stream(profile_id, page)
        obstacle_details["stream_info"] = stream_info

        # Call callback if provided
        if self.on_obstacle_callback:
            try:
                result = self.on_obstacle_callback(profile_id, obstacle_type, obstacle_details)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(f"[CaptchaHandler] Error in obstacle callback: {e}")

        # Auto-pause if enabled
        if auto_pause:
            await self._wait_for_resolution(page, profile_id, obstacle_type)

        return obstacle_type

    async def _capture_obstacle_details(
        self,
        page: Page,
        profile_id: str,
        obstacle_type: ObstacleType
    ) -> Dict[str, Any]:
        """Capture details about the obstacle"""
        details = {
            "profile_id": profile_id,
            "obstacle_type": obstacle_type.value,
            "timestamp": datetime.utcnow().isoformat(),
            "url": page.url,
            "screenshot_path": "",
            "page_title": "",
        }

        try:
            # Capture screenshot
            screenshot_path = await safe_screenshot(page, profile_id, f"obstacle_{obstacle_type.value}")
            details["screenshot_path"] = str(screenshot_path) if screenshot_path else ""

            # Capture page title
            try:
                details["page_title"] = await page.title()
            except Exception:
                pass

        except Exception as e:
            logger.error(f"[CaptchaHandler] Error capturing obstacle details: {e}")

        return details

    async def _wait_for_resolution(
        self,
        page: Page,
        profile_id: str,
        obstacle_type: ObstacleType,
        timeout_seconds: int = 300,  # 5 minutes default
        check_interval_seconds: int = 5
    ) -> bool:
        """
        Wait for human to resolve the obstacle

        Args:
            page: Playwright page
            profile_id: Profile ID
            obstacle_type: Type of obstacle
            timeout_seconds: Maximum time to wait
            check_interval_seconds: Interval between checks

        Returns:
            True if resolved, False if timeout
        """
        logger.info(f"[CaptchaHandler] Waiting for human resolution of {obstacle_type.value} (profile_id={profile_id})")

        elapsed = 0
        while elapsed < timeout_seconds:
            await asyncio.sleep(check_interval_seconds)
            elapsed += check_interval_seconds

            # Check if obstacle is still present
            current_obstacle = await CaptchaDetector.detect_obstacle(page)
            if not current_obstacle:
                logger.info(f"[CaptchaHandler] Obstacle resolved for profile_id={profile_id}")
                await self.video_stream_manager.stop_stream(profile_id)
                log_action(profile_id, f"obstacle_resolved_{obstacle_type.value}", {
                    "resolution_time_seconds": elapsed
                })
                return True

        logger.warning(f"[CaptchaHandler] Timeout waiting for obstacle resolution (profile_id={profile_id})")
        await self.video_stream_manager.stop_stream(profile_id)
        return False

    def get_obstacle_history(self, profile_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get obstacle history"""
        if profile_id:
            return [o for o in self.obstacle_history if o.get("profile_id") == profile_id]
        return self.obstacle_history
