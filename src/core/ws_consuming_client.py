"""
src/core/ws_consuming_client.py

Outgoing WebSocket client:
- Sends events to Control App consuming WS (e.g. ws://localhost:8002)

Supports sending:
- Chat
- AddDatingAppPerson
- UpdateDatingAppPerson
- Ack / Error (generic)

Design:
- Maintains one WS connection with auto-reconnect
- Uses an asyncio.Queue to avoid losing messages
- Safe to call send_* from anywhere (it enqueues)
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Dict, Optional

import websockets

from .event_bus import build_outgoing_event, dumps_event, build_ack, build_error

logger = logging.getLogger(__name__)


def _env(key: str, default: str) -> str:
    v = os.getenv(key)
    return v.strip() if v and v.strip() else default


class ConsumingAppsWSClient:
    """
    Outgoing event client to Control App.

    Usage:
        client = ConsumingAppsWSClient()
        await client.start()
        await client.send_chat(payload_dict)
    """

    def __init__(self, url: Optional[str] = None):
        self.url = url or _env("CONSUMING_APPS_WS_URL", "ws://localhost:8002")
        self._queue: "asyncio.Queue[Dict[str, Any]]" = asyncio.Queue()
        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None

        # Reconnect tuning
        self._reconnect_min = 1.0
        self._reconnect_max = 15.0

    async def start(self) -> None:
        """
        Starts background sender loop.
        """
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run_sender_loop())
        logger.info(f"✅ Outgoing WS client started for {self.url}")

    async def stop(self) -> None:
        """
        Stops background loop.
        """
        self._stop_event.set()
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5)
            except Exception:
                pass
        logger.info("🛑 Outgoing WS client stopped")

    async def _run_sender_loop(self) -> None:
        backoff = self._reconnect_min
        while not self._stop_event.is_set():
            try:
                logger.info(f"🔌 Connecting to consuming WS: {self.url}")
                async with websockets.connect(self.url, ping_interval=20, ping_timeout=20) as ws:
                    logger.info("✅ Connected to consuming WS")
                    backoff = self._reconnect_min

                    while not self._stop_event.is_set():
                        msg = await self._queue.get()
                        try:
                            await ws.send(dumps_event(msg))
                            logger.debug(f"⬆️ Sent outgoing event: {msg.get('endpoint')}")
                        except Exception as e:
                            logger.warning(f"⚠️ Send failed, re-queueing: {e}")
                            # Put back to queue and force reconnect
                            await self._queue.put(msg)
                            raise
                        finally:
                            self._queue.task_done()

            except Exception as e:
                logger.warning(f"❌ Outgoing WS connection error: {e}")
                await asyncio.sleep(backoff)
                backoff = min(self._reconnect_max, backoff * 1.6)

    # ----------------------------
    # Generic enqueue
    # ----------------------------

    async def send_event(self, endpoint: str, payload: Dict[str, Any], testing: bool = True) -> None:
        ev = build_outgoing_event(endpoint=endpoint, payload=payload, testing=testing)
        await self._queue.put(ev)

    async def send_ack(self, request_id: Optional[str] = None, testing: bool = True) -> None:
        await self._queue.put(build_ack(request_id=request_id, testing=testing))

    async def send_error(self, profile_id: str, message: str, request_id: Optional[str] = None, testing: bool = True,
                         details: Optional[Dict[str, Any]] = None) -> None:
        """
        Send error event

        Args:
            profile_id: Profile ID where error occurred
            message: Error message
            request_id: Optional request ID
            testing: Testing flag
            details: Additional error details
        """
        error_payload = {
            "profile_id": profile_id,
            "message": message,
            "request_id": request_id,
            **(details or {})
        }
        await self._queue.put(build_error(error=message, where=profile_id, request_id=request_id, testing=testing, details=error_payload))

    async def send_ack(self, profile_id: str, action: str, ok: bool = True, request_id: Optional[str] = None, 
                      testing: bool = True, **kwargs) -> None:
        """
        Send acknowledgement event

        Args:
            profile_id: Profile ID
            action: Action that was completed
            ok: Success status
            request_id: Optional request ID
            testing: Testing flag
            **kwargs: Additional data to include
        """
        ack_payload = {
            "profile_id": profile_id,
            "action": action,
            "ok": ok,
            "request_id": request_id,
            **kwargs
        }
        await self._queue.put(build_ack(request_id=request_id, testing=testing))

    async def send_chat(self, payload: Dict[str, Any], testing: bool = True) -> None:
        """
        endpoint: Chat
        payload: as per spec (clientId, controlAppPersonId, messages, suggestions, etc.)
        """
        await self.send_event("Chat", payload, testing=testing)

    async def add_dating_app_person(self, payload: Dict[str, Any], testing: bool = True) -> None:
        """
        endpoint: AddDatingAppPerson
        payload: person profile details etc.
        """
        await self.send_event("AddDatingAppPerson", payload, testing=testing)

    async def update_dating_app_person(self, payload: Dict[str, Any], testing: bool = True) -> None:
        """
        endpoint: UpdateDatingAppPerson
        """
        await self.send_event("UpdateDatingAppPerson", payload, testing=testing)

    def get_server_adapter(self):
        """
        Returns a server-like adapter for compatibility with components
        that expect a WebSocket server interface (e.g., MessageMonitor)
        """
        return ConsumingAppsServerAdapter(self)

    # Backward compatibility aliases
    close = stop
    run_forever = start
    run = start
    connect = start


class ConsumingAppsServerAdapter:
    """
    Adapter to make ConsumingAppsWSClient look like a server for compatibility
    """

    def __init__(self, client: ConsumingAppsWSClient):
        self.client = client

    async def send_message_data(self, profile_id: str, data: Dict[str, Any]) -> None:
        """
        Send message data via Chat event

        Args:
            profile_id: Profile ID
            data: Message data including prospect_data and message_data
        """
        # Extract data
        prospect_data = data.get("prospect_data", {})
        message_data = data.get("message_data", {})

        # Build Chat event payload per API spec
        chat_payload = {
            "clientId": profile_id,
            "controlAppPersonId": profile_id,
            "matchRequestId": prospect_data.get("profile_id", ""),
            "datingAppPersonInfo": {
                "name": prospect_data.get("basic_info", {}).get("name", ""),
            },
            "messages": message_data.get("messages", []),
            "suggestions": message_data.get("suggestions", []),
        }

        await self.client.send_chat(chat_payload)

    async def send_prospect_data(self, profile_id: str, prospects: list, request_id: Optional[str] = None) -> None:
        """
        Send prospect data via AddDatingAppPerson event

        Args:
            profile_id: Profile ID
            prospects: List of prospect profiles
            request_id: Optional request ID
        """
        # Build AddDatingAppPerson event payload per API spec
        payload = {
            "datingAppPersons": prospects,
            "clientId": profile_id,
            "controlAppPersonId": profile_id,
            "requestId": request_id or "",
        }

        await self.client.add_dating_app_person(payload)
