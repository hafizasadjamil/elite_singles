"""WebSocket server for sending data to consuming apps"""

import asyncio
import json
import logging
from typing import Dict, Any, Set
import websockets
from websockets.server import WebSocketServerProtocol
from .config import config


logger = logging.getLogger(__name__)


class ConsumingAppsWebSocketServer:
    """WebSocket server that sends scraped data and messages to consuming apps"""
    
    def __init__(self):
        self.clients: Set[WebSocketServerProtocol] = set()
        self._server = None
    
    async def register_client(self, websocket: WebSocketServerProtocol) -> None:
        """Register a new client connection"""
        self.clients.add(websocket)
        logger.info(f"New client connected. Total clients: {len(self.clients)}")
    
    async def unregister_client(self, websocket: WebSocketServerProtocol) -> None:
        """Unregister a client connection"""
        self.clients.discard(websocket)
        logger.info(f"Client disconnected. Total clients: {len(self.clients)}")
    
    async def handle_client(self, websocket: WebSocketServerProtocol, path: str) -> None:
        """Handle a client connection"""
        await self.register_client(websocket)
        try:
            async for message in websocket:
                # Consuming apps can send commands/requests
                try:
                    data = json.loads(message)
                    logger.debug(f"Received from client: {data}")
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON from client: {message}")
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self.unregister_client(websocket)
    
    async def send_prospect_data(self, profile_id: str, prospect_data: Dict[str, Any]) -> None:
        """Send scraped prospect data to all connected clients"""
        message = {
            "type": "prospect_data",
            "profile_id": profile_id,
            "data": prospect_data
        }
        await self.broadcast(message)
    
    async def send_message_data(self, profile_id: str, message_data: Dict[str, Any]) -> None:
        """Send message data to all connected clients"""
        message = {
            "type": "message_data",
            "profile_id": profile_id,
            "data": message_data
        }
        await self.broadcast(message)
    
    async def send_status_update(self, profile_id: str, status: str, details: Dict[str, Any] = None) -> None:
        """Send status update to all connected clients"""
        message = {
            "type": "status_update",
            "profile_id": profile_id,
            "status": status,
            "details": details or {}
        }
        await self.broadcast(message)
    
    async def broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcast message to all connected clients"""
        if not self.clients:
            return
        
        message_str = json.dumps(message)
        disconnected = set()
        
        for client in self.clients:
            try:
                await client.send(message_str)
            except Exception as e:
                logger.error(f"Error sending to client: {e}")
                disconnected.add(client)
        
        # Remove disconnected clients
        for client in disconnected:
            await self.unregister_client(client)
    
    async def start(self, host: str = "0.0.0.0", port: int = 8002) -> None:
        """Start the WebSocket server"""
        self._server = await websockets.serve(
            self.handle_client,
            host,
            port
        )
        logger.info(f"WebSocket server started on ws://{host}:{port}")
    
    async def stop(self) -> None:
        """Stop the WebSocket server"""
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            logger.info("WebSocket server stopped")

