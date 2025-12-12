"""Headless/headful state transfer for obstacle handling"""

import asyncio
import json
import logging
import base64
from typing import Dict, Any, Optional
import websockets
from playwright.async_api import Page
from .config import config


logger = logging.getLogger(__name__)


class StateTransfer:
    """Handles state transfer between headless and headful browser instances"""
    
    def __init__(self):
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
    
    async def connect(self) -> None:
        """Connect to state transfer service"""
        try:
            self.websocket = await websockets.connect(
                config.state_transfer_ws_url,
                ping_interval=20,
                ping_timeout=10
            )
            logger.info(f"Connected to state transfer service: {config.state_transfer_ws_url}")
        except Exception as e:
            logger.error(f"Failed to connect to state transfer service: {e}")
            raise
    
    async def disconnect(self) -> None:
        """Disconnect from state transfer service"""
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
    
    async def serialize_page_state(self, page: Page) -> Dict[str, Any]:
        """Serialize current page state"""
        state = {
            "url": page.url,
            "cookies": await page.context.cookies(),
            "local_storage": await page.evaluate("() => JSON.stringify(localStorage)"),
            "session_storage": await page.evaluate("() => JSON.stringify(sessionStorage)"),
        }
        return state
    
    async def restore_page_state(self, page: Page, state: Dict[str, Any]) -> None:
        """Restore page state"""
        # Navigate to URL
        await page.goto(state["url"], wait_until="networkidle")
        
        # Restore cookies
        if state.get("cookies"):
            await page.context.add_cookies(state["cookies"])
        
        # Restore local storage
        if state.get("local_storage"):
            await page.evaluate(f"""
                (storage) => {{
                    const data = JSON.parse(storage);
                    for (const key in data) {{
                        localStorage.setItem(key, data[key]);
                    }}
                }}
            """, state["local_storage"])
        
        # Restore session storage
        if state.get("session_storage"):
            await page.evaluate(f"""
                (storage) => {{
                    const data = JSON.parse(storage);
                    for (const key in data) {{
                        sessionStorage.setItem(key, data[key]);
                    }}
                }}
            """, state["session_storage"])
    
    async def transfer_to_headful(
        self,
        profile_id: str,
        state: Dict[str, Any],
        obstacle_type: str,
        obstacle_details: Dict[str, Any] = None
    ) -> None:
        """
        Transfer browser state to headful instance for obstacle resolution
        
        Args:
            profile_id: ID of the profile
            state: Serialized page state
            obstacle_type: Type of obstacle encountered
            obstacle_details: Additional details about the obstacle
        """
        if not self.websocket:
            await self.connect()
        
        message = {
            "type": "transfer_to_headful",
            "profile_id": profile_id,
            "state": state,
            "obstacle_type": obstacle_type,
            "obstacle_details": obstacle_details or {}
        }
        
        await self.websocket.send(json.dumps(message))
        logger.info(f"Transferred state to headful for profile {profile_id}, obstacle: {obstacle_type}")
    
    async def wait_for_state_return(self, profile_id: str, timeout: int = 300) -> Dict[str, Any]:
        """
        Wait for state to be returned from headful instance
        
        Args:
            profile_id: ID of the profile
            timeout: Maximum time to wait in seconds
        
        Returns:
            Updated state dictionary
        """
        if not self.websocket:
            await self.connect()
        
        try:
            # Wait for response
            message = await asyncio.wait_for(
                self.websocket.recv(),
                timeout=timeout
            )
            
            data = json.loads(message)
            
            if data.get("type") == "state_returned" and data.get("profile_id") == profile_id:
                logger.info(f"Received state return for profile {profile_id}")
                return data.get("state", {})
            else:
                logger.warning(f"Unexpected message while waiting for state return: {data}")
                return {}
        
        except asyncio.TimeoutError:
            logger.error(f"Timeout waiting for state return for profile {profile_id}")
            raise
    
    async def handle_obstacle(
        self,
        page: Page,
        profile_id: str,
        obstacle_type: str,
        obstacle_details: Dict[str, Any] = None
    ) -> None:
        """
        Complete obstacle handling flow: serialize, transfer, wait, restore
        
        Args:
            page: The page with the obstacle
            profile_id: ID of the profile
            obstacle_type: Type of obstacle
            obstacle_details: Additional details
        """
        logger.info(f"Handling obstacle for profile {profile_id}: {obstacle_type}")
        
        # Serialize current state
        state = await self.serialize_page_state(page)
        
        # Transfer to headful
        await self.transfer_to_headful(profile_id, state, obstacle_type, obstacle_details)
        
        # Wait for state return
        updated_state = await self.wait_for_state_return(profile_id)
        
        # Restore state
        if updated_state:
            await self.restore_page_state(page, updated_state)
            logger.info(f"State restored for profile {profile_id}")

