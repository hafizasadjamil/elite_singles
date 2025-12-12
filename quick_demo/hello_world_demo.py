"""Quick demo script demonstrating enterprise-level NST Browser automation with multiple parallel profile tabs"""

import asyncio
import logging
import sys
import os
import traceback
from typing import List, Dict
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from playwright.async_api import async_playwright, Browser, BrowserContext, Page, TimeoutError as PlaywrightTimeoutError
from src.core.config import config


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProfileTab:
    """Represents a single profile tab with its state"""
    
    def __init__(self, profile_id: str, page: Page):
        self.profile_id = profile_id
        self.page = page
        self.created_at = datetime.now()
        self.status = "initialized"
    
    async def execute_action(self, action_name: str, action_func):
        """Execute an action on this profile tab"""
        try:
            self.status = f"executing_{action_name}"
            logger.info(f"Profile {self.profile_id}: Starting action '{action_name}'")
            result = await action_func(self.page)
            self.status = f"completed_{action_name}"
            logger.info(f"Profile {self.profile_id}: Completed action '{action_name}'")
            return result
        except Exception as e:
            self.status = f"error_{action_name}"
            logger.error(f"Profile {self.profile_id}: Error in action '{action_name}': {e}")
            raise


class NSTBrowserManager:
    """Enterprise-level manager for NST Browser with multiple profile tabs"""
    
    def __init__(self, nst_browser_url: str):
        self.nst_browser_url = nst_browser_url
        self.playwright = None
        self.browser: Browser = None
        self.context: BrowserContext = None
        self.profile_tabs: Dict[str, ProfileTab] = {}
    
    async def connect(self) -> bool:
        """Connect to NST Browser"""
        logger.info("="*60)
        logger.info("STEP 1: Initializing Playwright...")
        try:
            self.playwright = await async_playwright().start()
            logger.info("STEP 1: ✓ Playwright initialized successfully")
        except Exception as e:
            logger.error(f"STEP 1: ✗ Failed to initialize Playwright: {e}")
            logger.error(f"STEP 1: Error details: {traceback.format_exc()}")
            return False
        
        logger.info("STEP 2: Connecting to NST Browser via CDP...")
        logger.info(f"STEP 2: NST Browser URL: {self.nst_browser_url}")
        try:
            self.browser = await self.playwright.chromium.connect_over_cdp(
                self.nst_browser_url,
                timeout=15000
            )
            logger.info("STEP 2: ✓ Connected to NST Browser successfully")
        except PlaywrightTimeoutError:
            logger.error("STEP 2: ✗ Timeout connecting to NST Browser")
            logger.error("STEP 2: Make sure NST Browser is running: docker-compose up -d nst-browser")
            print("\n" + "="*60)
            print("ERROR: Cannot connect to NST Browser (Timeout)")
            print("\nTo fix this:")
            print("1. Make sure Docker Desktop is running")
            print("2. Start NST Browser: docker-compose up -d nst-browser")
            print("3. Wait 10-15 seconds for it to start")
            print("4. Run this demo again")
            print("="*60 + "\n")
            return False
        except Exception as e:
            error_msg = str(e)
            logger.error(f"STEP 2: ✗ Failed to connect to NST Browser: {e}")
            if "ECONNREFUSED" in error_msg or "connection refused" in error_msg.lower():
                print("\n" + "="*60)
                print("ERROR: Cannot connect to NST Browser (Connection Refused)")
                print("\nThis means NST Browser is not running.")
                print("\nTo fix this:")
                print("1. Make sure Docker Desktop is running")
                print("2. Start NST Browser: docker-compose up -d nst-browser")
                print("3. Wait 10-15 seconds for it to start")
                print("4. Verify: docker-compose ps")
                print("5. Run this demo again")
                print("="*60 + "\n")
            return False
        
        logger.info("STEP 3: Getting or creating browser context...")
        contexts = self.browser.contexts
        if contexts:
            self.context = contexts[0]
            logger.info(f"STEP 3: ✓ Using existing context (found {len(contexts)} context(s))")
        else:
            logger.info("STEP 3: No existing contexts, creating new one...")
            try:
                self.context = await self.browser.new_context(
                    viewport={"width": 1920, "height": 1080},
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                )
                logger.info("STEP 3: ✓ Created new browser context")
            except Exception as e:
                logger.error(f"STEP 3: ✗ Failed to create context: {e}")
                return False
        
        logger.info("="*60)
        return True
    
    async def create_profile_tab(self, profile_id: str) -> ProfileTab:
        """
        Create a new profile tab (page) in the browser context
        
        This is the enterprise pattern: each profile gets its own tab
        """
        logger.info(f"STEP 4.{profile_id}: Creating new tab for profile '{profile_id}'...")
        try:
            page = await self.context.new_page()
            profile_tab = ProfileTab(profile_id, page)
            self.profile_tabs[profile_id] = profile_tab
            logger.info(f"STEP 4.{profile_id}: ✓ Tab created successfully")
            return profile_tab
        except Exception as e:
            logger.error(f"STEP 4.{profile_id}: ✗ Failed to create tab: {e}")
            logger.error(f"STEP 4.{profile_id}: Error details: {traceback.format_exc()}")
            raise
    
    async def create_multiple_profile_tabs(self, profile_ids: List[str]) -> Dict[str, ProfileTab]:
        """
        Create multiple profile tabs in parallel (enterprise best practice)
        
        This demonstrates concurrent tab creation for maximum efficiency
        """
        logger.info("="*60)
        logger.info(f"STEP 4: Creating {len(profile_ids)} profile tabs in parallel...")
        
        # Create all tabs concurrently using asyncio.gather
        tasks = [self.create_profile_tab(profile_id) for profile_id in profile_ids]
        
        try:
            profile_tabs = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Process results
            successful_tabs = {}
            for i, result in enumerate(profile_tabs):
                profile_id = profile_ids[i]
                if isinstance(result, Exception):
                    logger.error(f"STEP 4.{profile_id}: ✗ Failed: {result}")
                else:
                    successful_tabs[profile_id] = result
            
            logger.info(f"STEP 4: ✓ Created {len(successful_tabs)}/{len(profile_ids)} tabs successfully")
            logger.info("="*60)
            return successful_tabs
        
        except Exception as e:
            logger.error(f"STEP 4: ✗ Error creating tabs in parallel: {e}")
            logger.error(f"STEP 4: Error details: {traceback.format_exc()}")
            return {}
    
    async def execute_on_all_tabs(self, action_name: str, action_func, max_concurrent: int = 5):
        """
        Execute an action on all profile tabs in parallel with concurrency control
        
        Enterprise best practice: limit concurrent operations to avoid resource exhaustion
        """
        logger.info("="*60)
        logger.info(f"STEP 5: Executing '{action_name}' on {len(self.profile_tabs)} tabs (max {max_concurrent} concurrent)...")
        
        # Create semaphore to limit concurrency
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def execute_with_limit(profile_tab: ProfileTab):
            async with semaphore:
                return await profile_tab.execute_action(action_name, action_func)
        
        # Execute on all tabs concurrently with concurrency limit
        tasks = [execute_with_limit(tab) for tab in self.profile_tabs.values()]
        
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Count successes and failures
            successes = sum(1 for r in results if not isinstance(r, Exception))
            failures = sum(1 for r in results if isinstance(r, Exception))
            
            logger.info(f"STEP 5: ✓ Completed '{action_name}': {successes} succeeded, {failures} failed")
            logger.info("="*60)
            return results
        
        except Exception as e:
            logger.error(f"STEP 5: ✗ Error executing '{action_name}': {e}")
            logger.error(f"STEP 5: Error details: {traceback.format_exc()}")
            return []
    
    async def close_profile_tab(self, profile_id: str):
        """Close a specific profile tab"""
        if profile_id in self.profile_tabs:
            try:
                await self.profile_tabs[profile_id].page.close()
                del self.profile_tabs[profile_id]
                logger.info(f"Closed tab for profile '{profile_id}'")
            except Exception as e:
                logger.error(f"Error closing tab for profile '{profile_id}': {e}")
    
    async def close_all_tabs(self):
        """Close all profile tabs"""
        logger.info("STEP 6: Closing all profile tabs...")
        tasks = [self.close_profile_tab(profile_id) for profile_id in list(self.profile_tabs.keys())]
        await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("STEP 6: ✓ All tabs closed")
    
    async def disconnect(self):
        """Disconnect from NST Browser"""
        logger.info("STEP 7: Disconnecting from NST Browser...")
        await self.close_all_tabs()
        
        if self.context:
            try:
                await self.context.close()
            except:
                pass
        
        if self.browser:
            try:
                await self.browser.close()
            except:
                pass
        
        if self.playwright:
            try:
                await self.playwright.stop()
                logger.info("STEP 7: ✓ Disconnected successfully")
            except Exception as e:
                logger.warning(f"STEP 7: ⚠ Error stopping Playwright: {e}")


# Action functions (enterprise pattern: reusable, testable actions)
async def load_test_page(page: Page) -> bool:
    """Load a test HTML page with an input field"""
    test_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>NST Browser Test - Profile Tab</title>
        <style>
            body { font-family: Arial, sans-serif; padding: 20px; }
            input { font-size: 18px; padding: 10px; width: 300px; margin: 10px 0; }
            .status { color: green; font-weight: bold; }
        </style>
    </head>
    <body>
        <h1>NST Browser Automation Test</h1>
        <p>Profile Tab ID: <span id="profile-id"></span></p>
        <input type="text" id="test-input" placeholder="Type here..." />
        <p id="output" class="status"></p>
    </body>
    </html>
    """
    try:
        await page.set_content(test_html)
        await page.wait_for_load_state("domcontentloaded", timeout=5000)
        return True
    except Exception as e:
        logger.error(f"Error loading test page: {e}")
        return False


async def type_hello_world(page: Page) -> str:
    """Type 'Hello world' in the input field"""
    try:
        # Find and click input field
        input_field = await page.query_selector('#test-input')
        if not input_field:
            raise Exception("Input field not found")
        
        await input_field.click()
        await asyncio.sleep(0.3)  # Small delay for focus
        
        # Type the text
        await page.keyboard.type("Hello world", delay=50)
        await asyncio.sleep(0.3)  # Wait for typing to complete
        
        # Read back the value
        value = await input_field.input_value()
        return value
    
    except Exception as e:
        logger.error(f"Error typing text: {e}")
        raise


async def verify_text(page: Page, expected: str) -> bool:
    """Verify that the input field contains the expected text"""
    try:
        input_field = await page.query_selector('#test-input')
        if not input_field:
            return False
        
        value = await input_field.input_value()
        return value == expected
    
    except Exception as e:
        logger.error(f"Error verifying text: {e}")
        return False


async def hello_world_demo():
    """
    Enterprise-level demo: Multiple profile tabs in parallel
    
    This demonstrates:
    1. Connecting to NST Browser
    2. Creating multiple profile tabs concurrently
    3. Executing actions on all tabs in parallel with concurrency control
    4. Proper error handling and resource cleanup
    """
    print("\n" + "="*70)
    print("ENTERPRISE NST BROWSER DEMO - Multiple Profile Tabs in Parallel")
    print("="*70 + "\n")
    
    manager = NSTBrowserManager(config.nst_browser_url)
    
    try:
        # Step 1-3: Connect to NST Browser
        if not await manager.connect():
            print("\n" + "="*70)
            print("TIP: You can test with a local browser using:")
            print("  python quick_demo/hello_world_demo.py --local")
            print("="*70 + "\n")
            return False
        
        # Step 4: Create multiple profile tabs in parallel
        profile_ids = ["profile-1", "profile-2", "profile-3", "profile-4", "profile-5"]
        logger.info(f"Creating {len(profile_ids)} profile tabs to demonstrate parallel execution...")
        
        tabs = await manager.create_multiple_profile_tabs(profile_ids)
        
        if not tabs:
            logger.error("Failed to create any profile tabs")
            return False
        
        logger.info(f"Successfully created {len(tabs)} profile tabs")
        
        # Step 5: Execute actions on all tabs in parallel
        # Action 1: Load test pages
        logger.info("\n" + "="*70)
        logger.info("ACTION 1: Loading test pages on all tabs in parallel...")
        logger.info("="*70)
        await manager.execute_on_all_tabs("load_page", load_test_page, max_concurrent=5)
        
        # Small delay to ensure pages are loaded
        await asyncio.sleep(1)
        
        # Action 2: Type "Hello world" on all tabs
        logger.info("\n" + "="*70)
        logger.info("ACTION 2: Typing 'Hello world' on all tabs in parallel...")
        logger.info("="*70)
        results = await manager.execute_on_all_tabs("type_text", type_hello_world, max_concurrent=5)
        
        # Verify results
        logger.info("\n" + "="*70)
        logger.info("ACTION 3: Verifying text on all tabs...")
        logger.info("="*70)
        verification_results = await manager.execute_on_all_tabs(
            "verify_text",
            lambda page: verify_text(page, "Hello world"),
            max_concurrent=5
        )
        
        # Report results
        successful_verifications = sum(1 for r in verification_results if r is True)
        logger.info("\n" + "="*70)
        logger.info(f"RESULTS: {successful_verifications}/{len(tabs)} tabs successfully typed and verified 'Hello world'")
        logger.info("="*70)
        
        print("\n" + "="*70)
        print("SUCCESS! Enterprise demo completed!")
        print(f"  - Created {len(tabs)} profile tabs in parallel")
        print(f"  - Executed actions concurrently with concurrency control")
        print(f"  - Verified {successful_verifications}/{len(tabs)} tabs successfully")
        print("="*70 + "\n")
        
        # Keep tabs open for a few seconds to observe
        logger.info("Keeping tabs open for 5 seconds for observation...")
        await asyncio.sleep(5)
        
        return True
    
    except Exception as e:
        logger.error(f"✗ Unexpected error in demo: {e}")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(f"Error details: {traceback.format_exc()}")
        print("\n" + "="*70)
        print("ERROR: Demo failed with unexpected error")
        print(f"Error: {e}")
        print("="*70 + "\n")
        return False
    
    finally:
        # Step 6-7: Cleanup
        await manager.disconnect()
        logger.info("Demo finished")


async def hello_world_demo_local():
    """Local browser fallback demonstrating parallel tabs (without NST Browser)"""
    print("\n" + "="*70)
    print("LOCAL BROWSER DEMO - Multiple Tabs in Parallel")
    print("="*70 + "\n")
    
    logger.info("Starting local browser demo with multiple parallel tabs...")
    
    playwright = None
    browser = None
    context = None
    pages = {}
    
    try:
        logger.info("STEP 1: Starting Playwright...")
        playwright = await async_playwright().start()
        logger.info("STEP 1: Playwright started")
        
        logger.info("STEP 2: Launching local Chromium browser...")
        browser = await playwright.chromium.launch(headless=False)
        logger.info("STEP 2: Browser launched")
        
        logger.info("STEP 3: Creating browser context...")
        context = await browser.new_context(viewport={"width": 1920, "height": 1080})
        logger.info("STEP 3: Context created")
        
        # Create multiple tabs in parallel
        profile_ids = ["local-profile-1", "local-profile-2", "local-profile-3"]
        logger.info(f"STEP 4: Creating {len(profile_ids)} tabs in parallel...")
        
        async def create_tab(profile_id: str):
            page = await context.new_page()
            pages[profile_id] = page
            logger.info(f"STEP 4.{profile_id}: Tab created")
            return page
        
        # Create all tabs concurrently
        await asyncio.gather(*[create_tab(pid) for pid in profile_ids])
        logger.info(f"STEP 4: Created {len(pages)} tabs successfully")
        
        # Load pages in parallel
        logger.info("STEP 5: Loading test pages on all tabs in parallel...")
        await asyncio.gather(*[load_test_page(page) for page in pages.values()])
        logger.info("STEP 5: All pages loaded")
        
        await asyncio.sleep(0.5)
        
        # Type on all tabs in parallel
        logger.info("STEP 6: Typing 'Hello world' on all tabs in parallel...")
        results = await asyncio.gather(*[type_hello_world(page) for page in pages.values()], return_exceptions=True)
        
        # Verify all tabs
        logger.info("STEP 7: Verifying text on all tabs...")
        verifications = await asyncio.gather(*[verify_text(page, "Hello world") for page in pages.values()], return_exceptions=True)
        
        successful = sum(1 for v in verifications if v is True)
        logger.info(f"STEP 7: {successful}/{len(pages)} tabs verified successfully")
        
        print("\n" + "="*70)
        print("SUCCESS! Local browser demo completed!")
        print(f"  - Created {len(pages)} tabs in parallel")
        print(f"  - Executed actions concurrently")
        print(f"  - Verified {successful}/{len(pages)} tabs successfully")
        print("="*70 + "\n")
        
        logger.info("Keeping tabs open for 5 seconds...")
        await asyncio.sleep(5)
        
        # Close all tabs
        logger.info("STEP 8: Closing all tabs...")
        await asyncio.gather(*[page.close() for page in pages.values()], return_exceptions=True)
        logger.info("STEP 8: All tabs closed")
        
        await browser.close()
        return True
        
    except Exception as e:
        logger.error(f"Error in local demo: {e}")
        logger.error(traceback.format_exc())
        return False
    finally:
        if playwright:
            await playwright.stop()


if __name__ == "__main__":
    import sys
    
    # Check if --local flag is provided
    use_local = "--local" in sys.argv or "-l" in sys.argv
    
    if use_local:
        print("Using local browser mode (--local flag detected)")
        asyncio.run(hello_world_demo_local())
    else:
        # Try NST Browser with multiple tabs
        result = asyncio.run(hello_world_demo())
        if not result:
            print("\n" + "="*70)
            print("TIP: You can test the typing functionality with a local browser:")
            print("  python quick_demo/hello_world_demo.py --local")
            print("="*70 + "\n")
