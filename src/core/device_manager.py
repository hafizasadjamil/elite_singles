"""
src/core/device_manager.py

Device/Page manager:
- Local mode: uses Playwright chromium.launch(headless=...)
- NST mode: connects to NST via CDP websocket (chromium.connect_over_cdp)

Supports:
- One shared Playwright instance
- One shared browser connection (local OR NST)
- Multiple contexts/pages per profile (simple mapping)

Env vars supported:
- USE_NST=true/false (default false)
- NST_BROWSER_URL=ws://localhost:3000
- DEV_MODE=true/false (default false)  -> headful if true in local mode
"""

from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, Optional

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright


def _env_bool(key: str, default: bool = False) -> bool:
    v = os.getenv(key)
    if v is None:
        return default
    return v.strip().lower() in ("1", "true", "yes", "y", "on")


def _env_str(key: str, default: str) -> str:
    v = os.getenv(key)
    return v.strip() if v and v.strip() else default


class DeviceManager:
    """
    Manages Playwright browser + pages.

    Minimal but scalable:
    - get_page(profile_id) returns a Page dedicated to that profile_id
    - multiple profile tabs supported
    """

    def __init__(self) -> None:
        self.use_nst = _env_bool("USE_NST", False)
        self.nst_url = _env_str("NST_BROWSER_URL", "ws://localhost:3000")
        self.dev_mode = _env_bool("DEV_MODE", False)

        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None

        self._contexts: Dict[str, BrowserContext] = {}
        self._pages: Dict[str, Page] = {}
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        """
        Initialize Playwright + Browser.
        """
        async with self._lock:
            if self._pw and self._browser:
                return

            self._pw = await async_playwright().start()

            if self.use_nst:
                # NST mode: connect over CDP
                # Note: browserless-style CDP may return a Browser object
                self._browser = await self._pw.chromium.connect_over_cdp(self.nst_url)
            else:
                # Local mode
                self._browser = await self._pw.chromium.launch(headless=not self.dev_mode)

    async def stop(self) -> None:
        """
        Cleanup: close contexts and browser.
        """
        async with self._lock:
            # Close per-profile pages/contexts
            for pid, page in list(self._pages.items()):
                try:
                    await page.close()
                except Exception:
                    pass
            self._pages.clear()

            for pid, ctx in list(self._contexts.items()):
                try:
                    await ctx.close()
                except Exception:
                    pass
            self._contexts.clear()

            # Close browser + playwright
            if self._browser:
                try:
                    await self._browser.close()
                except Exception:
                    pass
                self._browser = None

            if self._pw:
                try:
                    await self._pw.stop()
                except Exception:
                    pass
                self._pw = None

    async def get_page(self, profile_id: str) -> Page:
        """
        Returns a stable Page for a given profile_id.
        Creates a new context + page if missing.
        """
        await self.start()

        async with self._lock:
            if profile_id in self._pages:
                return self._pages[profile_id]

            assert self._browser is not None

            # Create a context per profile for isolation
            ctx = await self._browser.new_context()
            page = await ctx.new_page()

            self._contexts[profile_id] = ctx
            self._pages[profile_id] = page
            return page

    async def close_profile(self, profile_id: str) -> None:
        """
        Close one profile's page/context.
        """
        async with self._lock:
            page = self._pages.pop(profile_id, None)
            if page:
                try:
                    await page.close()
                except Exception:
                    pass

            ctx = self._contexts.pop(profile_id, None)
            if ctx:
                try:
                    await ctx.close()
                except Exception:
                    pass
