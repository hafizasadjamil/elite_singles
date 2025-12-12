"""NST Browser connection and tab management"""

import asyncio
from typing import Dict, Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from .config import config


class BrowserManager:
    """Manages Playwright connection to NST Browser and tab lifecycle"""
    
    def __init__(self):
        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.pages: Dict[str, Page] = {}  # profile_id -> Page
        self._connected = False
    
    async def connect(self) -> None:
        """Connect to NST Browser"""
        if self._connected:
            return
        
        self.playwright = await async_playwright().start()
        
        # Connect to NST Browser via CDP
        self.browser = await self.playwright.chromium.connect_over_cdp(
            config.nst_browser_url
        )
        
        # Get or create default context
        contexts = self.browser.contexts
        if contexts:
            self.context = contexts[0]
        else:
            self.context = await self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
        
        self._connected = True
    
    async def create_profile_tab(self, profile_id: str) -> Page:
        """Create a new tab (page) for a profile"""
        if not self._connected:
            await self.connect()
        
        if profile_id in self.pages:
            return self.pages[profile_id]
        
        page = await self.context.new_page()
        self.pages[profile_id] = page
        
        return page
    
    async def get_profile_tab(self, profile_id: str) -> Optional[Page]:
        """Get existing tab for a profile"""
        return self.pages.get(profile_id)
    
    async def close_profile_tab(self, profile_id: str) -> None:
        """Close a profile's tab"""
        if profile_id in self.pages:
            page = self.pages[profile_id]
            await page.close()
            del self.pages[profile_id]
    
    async def close_all_tabs(self) -> None:
        """Close all profile tabs"""
        for profile_id in list(self.pages.keys()):
            await self.close_profile_tab(profile_id)
    
    async def disconnect(self) -> None:
        """Disconnect from NST Browser"""
        await self.close_all_tabs()
        
        if self.context:
            await self.context.close()
        
        if self.browser:
            await self.browser.close()
        
        if self.playwright:
            await self.playwright.stop()
        
        self._connected = False
        self.pages.clear()
    
    async def __aenter__(self):
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.disconnect()

