"""
src/core/ws_profile_server.py

WebSocket server (incoming) on ws://localhost:8001
Handles:
- createAccount
- setProfile
- sendMessage

It forwards messages to an orchestrator that must implement:
    async def handle_incoming(self, msg: dict) -> Optional[dict]

If orchestrator returns a dict, we send it back.
Otherwise we send a standard Ack response.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

import websockets
from websockets.server import WebSocketServerProtocol

from .event_bus import (
    parse_raw_message,
    normalize_incoming_message,
    build_ack,
    build_error,
    dumps_event,
)

logger = logging.getLogger(__name__)


class ProfileDataWSServer:
    def __init__(self, orchestrator: Any, host: str = "localhost", port: int = 8001):
        self.orchestrator = orchestrator
        self.host = host
        self.port = port

    async def _handle_one_message(self, ws: WebSocketServerProtocol, raw: str) -> None:
        """
        Parse, validate envelope, forward to orchestrator, reply.
        """
        try:
            msg_dict = parse_raw_message(raw)
            incoming = normalize_incoming_message(msg_dict)

            endpoint = incoming.resolved_endpoint()
            if not endpoint:
                await ws.send(dumps_event(build_error("Missing 'endpoint' or 'event' in message", where="ws_profile_server")))
                return

            logger.info(f"⬇️ WS incoming endpoint={endpoint}")

            # Call orchestrator
            response: Optional[Dict[str, Any]] = None
            if hasattr(self.orchestrator, "handle_incoming"):
                response = await self.orchestrator.handle_incoming(incoming.model_dump())
            else:
                logger.warning("Orchestrator has no handle_incoming(); sending generic Ack")

            # Send response
            if response is None:
                # Try to preserve requestId if present
                req_id = None
                payload = incoming.payload or {}
                if isinstance(payload, dict):
                    req_id = payload.get("requestId")
                await ws.send(dumps_event(build_ack(request_id=req_id, testing=bool(incoming.testing))))
            else:
                await ws.send(dumps_event(response))

        except Exception as e:
            logger.exception("❌ WS message handling failed")
            await ws.send(dumps_event(build_error(str(e), where="ws_profile_server")))

    async def handler(self, ws: WebSocketServerProtocol) -> None:
        """
        Client connection handler: loop over messages.
        """
        peer = getattr(ws, "remote_address", None)
        logger.info(f"✅ Control app connected: {peer}")

        try:
            async for raw in ws:
                await self._handle_one_message(ws, raw)
        except websockets.ConnectionClosed:
            logger.info(f"🔌 Client disconnected: {peer}")
        except Exception:
            logger.exception("❌ WS connection error")
        finally:
            logger.info(f"🧹 Connection closed: {peer}")

    async def start(self) -> None:
        """
        Start server and run forever.
        """
        logger.info(f"✅ Starting PROFILE_DATA_WS on ws://{self.host}:{self.port}")

        async with websockets.serve(self.handler, self.host, self.port):
            # Run forever
            await asyncio.Future()
