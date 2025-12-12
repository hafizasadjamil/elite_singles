"""WebSocket client for receiving profile data"""

import asyncio
import json
import logging
from typing import Callable, Optional
import websockets
from websockets.exceptions import ConnectionClosed
from .config import config


logger = logging.getLogger(__name__)


class ProfileDataWebSocketClient:
    """WebSocket client that receives profile data from external service"""
    
    def __init__(self, on_profile_data: Callable, on_profile_update: Callable):
        """
        Initialize WebSocket client
        
        Args:
            on_profile_data: Callback for new profile data (profile_id, profile_data)
            on_profile_update: Callback for profile updates (profile_id, update_data)
        """
        self.on_profile_data = on_profile_data
        self.on_profile_update = on_profile_update
        self.websocket: Optional[websockets.WebSocketServerProtocol] = None
        self._running = False
        self._reconnect_delay = 5
    
    async def connect(self) -> None:
        """Connect to profile data WebSocket server"""
        while not self._running:
            try:
                self.websocket = await websockets.connect(
                    config.profile_data_ws_url,
                    ping_interval=20,
                    ping_timeout=10
                )
                self._running = True
                self._reconnect_delay = 5
                logger.info(f"Connected to profile data WebSocket: {config.profile_data_ws_url}")
                break
            except Exception as e:
                logger.error(f"Failed to connect to profile data WebSocket: {e}")
                logger.info(f"Retrying in {self._reconnect_delay} seconds...")
                await asyncio.sleep(self._reconnect_delay)
                self._reconnect_delay = min(self._reconnect_delay * 2, 60)
    
    async def listen(self) -> None:
        """Listen for incoming messages"""
        while self._running:
            try:
                if not self.websocket:
                    await self.connect()
                
                message = await self.websocket.recv()
                data = json.loads(message)
                
                message_type = data.get("type")
                
                if message_type == "new_profile":
                    profile_id = data.get("profile_id")
                    profile_data = data.get("profile_data", {})
                    await self.on_profile_data(profile_id, profile_data)
                
                elif message_type == "profile_update":
                    profile_id = data.get("profile_id")
                    update_data = data.get("update_data", {})
                    await self.on_profile_update(profile_id, update_data)
                
                else:
                    logger.warning(f"Unknown message type: {message_type}")
            
            except ConnectionClosed:
                logger.warning("WebSocket connection closed, reconnecting...")
                self._running = False
                await self.connect()
            
            except Exception as e:
                logger.error(f"Error in WebSocket listener: {e}")
                await asyncio.sleep(1)
    
    async def disconnect(self) -> None:
        """Disconnect from WebSocket server"""
        self._running = False
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
    
    async def start(self) -> None:
        """Start listening (non-blocking)"""
        await self.connect()
        asyncio.create_task(self.listen())

    async def send_json(self, data: dict):
        await self.ws.send(json.dumps(data))

