"""
src/core/anti_detect.py

Anti-detection and anti-ban measures:
- Fingerprint randomization (user agent, viewport, timezone)
- Proxy configuration support (residential proxies)
- Human-like behavior simulation
- Detection evasion techniques
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


@dataclass
class BrowserFingerprint:
    """Browser fingerprint configuration"""
    user_agent: str
    viewport_width: int
    viewport_height: int
    timezone_id: str
    locale: str
    color_depth: int = 24
    device_scale_factor: float = 1.0
    has_touch: bool = False
    is_mobile: bool = False


@dataclass
class ProxyConfig:
    """Proxy configuration"""
    server: str
    username: Optional[str] = None
    password: Optional[str] = None


class AntiDetect:
    """Anti-detection utilities"""

    USER_AGENTS = [
        # Windows Chrome
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
        # Windows Edge
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        # macOS Chrome
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        # macOS Safari
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    ]

    VIEWPORTS = [
        (1920, 1080),
        (1366, 768),
        (1536, 864),
        (1440, 900),
        (1280, 720),
    ]

    TIMEZONES = [
        "America/New_York",
        "America/Chicago",
        "America/Los_Angeles",
        "America/Denver",
        "America/Phoenix",
        "Europe/London",
        "Europe/Paris",
        "Europe/Berlin",
    ]

    LOCALES = [
        "en-US",
        "en-GB",
        "en-CA",
    ]

    @classmethod
    def generate_fingerprint(cls) -> BrowserFingerprint:
        """Generate a random browser fingerprint"""
        user_agent = random.choice(cls.USER_AGENTS)
        viewport = random.choice(cls.VIEWPORTS)
        timezone = random.choice(cls.TIMEZONES)
        locale = random.choice(cls.LOCALES)

        # Add subtle randomization to viewport
        width = viewport[0] + random.randint(-50, 50)
        height = viewport[1] + random.randint(-30, 30)

        return BrowserFingerprint(
            user_agent=user_agent,
            viewport_width=width,
            viewport_height=height,
            timezone_id=timezone,
            locale=locale,
            color_depth=24,
            device_scale_factor=random.choice([1.0, 1.25, 1.5]),
            has_touch=False,
            is_mobile=False,
        )

    @classmethod
    async def apply_fingerprint(cls, context, fingerprint: BrowserFingerprint) -> None:
        """Apply fingerprint to browser context"""
        try:
            # Set viewport
            if hasattr(context, "set_viewport_size"):
                await context.set_viewport_size({
                    "width": fingerprint.viewport_width,
                    "height": fingerprint.viewport_height
                })

            # Note: user_agent, timezone, locale should be set during context creation
            logger.info(f"[AntiDetect] Applied fingerprint: {fingerprint.user_agent[:50]}...")
        except Exception as e:
            logger.warning(f"[AntiDetect] Failed to apply fingerprint: {e}")

    @classmethod
    def get_context_options(cls, fingerprint: BrowserFingerprint, proxy: Optional[ProxyConfig] = None) -> Dict[str, Any]:
        """Get browser context options with fingerprint and proxy"""
        options: Dict[str, Any] = {
            "user_agent": fingerprint.user_agent,
            "viewport": {
                "width": fingerprint.viewport_width,
                "height": fingerprint.viewport_height,
            },
            "timezone_id": fingerprint.timezone_id,
            "locale": fingerprint.locale,
            "color_scheme": "light",
            "device_scale_factor": fingerprint.device_scale_factor,
            "has_touch": fingerprint.has_touch,
            "is_mobile": fingerprint.is_mobile,
            # Additional stealth
            "permissions": [],
            "geolocation": None,
            "accept_downloads": True,
        }

        # Add proxy if provided
        if proxy:
            options["proxy"] = {
                "server": proxy.server,
            }
            if proxy.username:
                options["proxy"]["username"] = proxy.username
            if proxy.password:
                options["proxy"]["password"] = proxy.password

        return options

    @classmethod
    async def inject_stealth_scripts(cls, page) -> None:
        """Inject JavaScript to hide automation indicators"""
        stealth_script = """
        // Overwrite the navigator.webdriver property
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined
        });

        // Mock plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5]
        });

        // Mock languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en']
        });

        // Chrome runtime
        window.chrome = { runtime: {} };

        // Permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );
        """

        try:
            await page.add_init_script(stealth_script)
            logger.debug("[AntiDetect] Injected stealth scripts")
        except Exception as e:
            logger.warning(f"[AntiDetect] Failed to inject stealth scripts: {e}")


class HumanBehavior:
    """Human-like behavior simulation"""

    @staticmethod
    def random_delay(min_ms: int = 500, max_ms: int = 2000) -> int:
        """Generate random delay in milliseconds"""
        return random.randint(min_ms, max_ms)

    @staticmethod
    def random_typing_delay() -> int:
        """Generate random typing delay per character"""
        return random.randint(30, 120)

    @staticmethod
    def random_mouse_move_delay() -> int:
        """Generate random mouse movement delay"""
        return random.randint(100, 400)

    @staticmethod
    async def random_scroll(page, max_scroll: int = 3) -> None:
        """Perform random scrolling"""
        try:
            for _ in range(random.randint(1, max_scroll)):
                scroll_amount = random.randint(100, 500)
                await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
                await page.wait_for_timeout(HumanBehavior.random_delay(200, 800))
        except Exception as e:
            logger.debug(f"[HumanBehavior] Random scroll failed: {e}")

    @staticmethod
    async def random_mouse_movement(page) -> None:
        """Simulate random mouse movements"""
        try:
            viewport = page.viewport_size
            if viewport:
                x = random.randint(0, viewport["width"])
                y = random.randint(0, viewport["height"])
                await page.mouse.move(x, y)
                await page.wait_for_timeout(HumanBehavior.random_mouse_move_delay())
        except Exception as e:
            logger.debug(f"[HumanBehavior] Random mouse movement failed: {e}")

    @staticmethod
    async def simulate_reading(page, min_ms: int = 2000, max_ms: int = 8000) -> None:
        """Simulate reading time on a page"""
        delay = random.randint(min_ms, max_ms)
        await page.wait_for_timeout(delay)
