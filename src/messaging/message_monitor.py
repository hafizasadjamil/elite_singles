"""Main MessageMonitor class"""

import asyncio
import logging
from typing import Dict, Any, Callable
from playwright.async_api import Page
from core.websocket_server import ConsumingAppsWebSocketServer
from .pixel_detector import PixelDetector
from .dom_monitor import DOMMonitor
from .message_scraper import MessageScraper
from .message_sender import MessageSender


logger = logging.getLogger(__name__)


class MessageMonitor:
    """Monitors for new messages and handles messaging"""
    
    def __init__(
        self,
        page: Page,
        profile_id: str,
        websocket_server: ConsumingAppsWebSocketServer
    ):
        """
        Initialize MessageMonitor
        
        Args:
            page: Playwright page instance
            profile_id: ID of the profile
            websocket_server: WebSocket server for sending data
        """
        self.page = page
        self.profile_id = profile_id
        self.websocket_server = websocket_server
        self.pixel_detector = PixelDetector(page)
        self.dom_monitor = DOMMonitor(page)
        self.message_scraper = MessageScraper(page)
        self.message_sender = MessageSender(page)
        self._monitoring = False
    
    async def start_monitoring(self) -> None:
        """Start monitoring for new messages"""
        self._monitoring = True
        logger.info(f"Started message monitoring for profile {self.profile_id}")
        
        # Navigate to messages if not already there
        current_url = self.page.url
        if "messages" not in current_url:
            await self.page.goto("https://www.elite_singles.com/messages", wait_until="networkidle")
        
        # Start monitoring loop
        while self._monitoring:
            try:
                # Check for new messages via pixel diff
                pixel_change = await self.pixel_detector.check_for_changes()
                
                # Check for new messages via DOM
                dom_change = await self.dom_monitor.check_for_new_messages()
                
                if pixel_change or dom_change:
                    logger.info(f"New message detected for profile {self.profile_id}")
                    await self.handle_new_message()
                
                # Wait before next check
                await asyncio.sleep(1.0)
            
            except Exception as e:
                logger.error(f"Error in message monitoring: {e}")
                await asyncio.sleep(1.0)
    
    async def stop_monitoring(self) -> None:
        """Stop monitoring for new messages"""
        self._monitoring = False
        logger.info(f"Stopped message monitoring for profile {self.profile_id}")
    
    async def handle_new_message(self) -> None:
        """Handle a newly detected message"""
        try:
            # Get the conversation with the new message
            conversation = await self.dom_monitor.get_new_conversation()
            
            if not conversation:
                return
            
            # Open the conversation
            conversation_element = conversation.get("element")
            if conversation_element:
                await conversation_element.click()
                await self.page.wait_for_load_state("networkidle")
            else:
                logger.warning("No conversation element found")
                return
            
            # Scrape the prospect profile
            from ..prospect_info.prospect_scraper import ProspectScraper
            scraper = ProspectScraper(self.page)
            prospect_data = await scraper.scrape_profile(conversation.get("profile_id", "unknown"))
            
            # Scrape the message content
            message_data = await self.message_scraper.scrape_messages()
            
            # Send to consuming apps
            await self.websocket_server.send_message_data(self.profile_id, {
                "prospect_data": prospect_data,
                "message_data": message_data
            })
            
            logger.info(f"Processed new message for profile {self.profile_id}")
        
        except Exception as e:
            logger.error(f"Error handling new message: {e}")
    
    async def send_message(self, conversation_id: str, message_text: str) -> bool:
        """
        Send a message to a conversation
        
        Args:
            conversation_id: ID of the conversation
            message_text: Text of the message to send
        
        Returns:
            True if message was sent successfully
        """
        try:
            return await self.message_sender.send_message(conversation_id, message_text)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False

