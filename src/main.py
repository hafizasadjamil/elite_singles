from __future__ import annotations

import asyncio
import json
import signal
from dataclasses import dataclass
from typing import Any, Dict, Optional

from core.logger import get_logger, log_action, safe_screenshot
from core.state_store import StateStore
from core.device_manager import DeviceManager
from core.ws_profile_server import ProfileDataWSServer
from core.ws_consuming_client import ConsumingAppsWSClient
from core.ban_handler import BanHandler, BanDetector
from core.captcha_handler import CaptchaHandler, VideoStreamManager
from core.anti_detect import HumanBehavior

# Feature modules
from profile_creation.profile_creator import ProfileCreator
from profile_editing.profile_editor import ProfileEditor
from swiping.swipe_manager import SwipeManager
from messaging.message_monitor import MessageMonitor


logger = get_logger(__name__)


@dataclass
class RuntimeConfig:
    profile_ws_url: str = "ws://localhost:8001"
    consuming_ws_url: str = "ws://localhost:8002"


class Orchestrator:
    """
    Main orchestration layer.
    - Receives incoming commands on ws://localhost:8001
    - Runs automation on a Playwright Page (per profile tab)
    - Emits outgoing events to ws://localhost:8002 (Control/Consuming app)
    """

    def __init__(self, config: RuntimeConfig):
        self.config = config

        # infra
        self.state = StateStore()
        self.device_manager = DeviceManager()
        self.outgoing = ConsumingAppsWSClient(self.config.consuming_ws_url)
        
        # Anti-ban and obstacle handling
        self.ban_handler = BanHandler(on_ban_callback=self._on_ban_detected)
        self.video_stream_manager = VideoStreamManager()
        self.captcha_handler = CaptchaHandler(
            on_obstacle_callback=self._on_obstacle_detected,
            video_stream_manager=self.video_stream_manager
        )

        # incoming ws server
        # Incoming WS server (constructor differs across versions)
        try:
            self.profile_server = ProfileDataWSServer(
                ws_url=self.config.profile_ws_url,
                on_message=self._on_incoming_event,
            )
        except TypeError:
            # fallback to older signature: (host, port, on_message) or (on_message, host, port)
            host = "localhost"
            port = 8001

            # Parse ws://localhost:8001
            try:
                url = self.config.profile_ws_url.replace("ws://", "").replace("wss://", "")
                if ":" in url:
                    host, p = url.split(":", 1)
                    port = int(p)
                else:
                    host = url
            except Exception:
                pass

            try:
                self.profile_server = ProfileDataWSServer(host=host, port=port, on_message=self._on_incoming_event)
            except TypeError:
                self.profile_server = ProfileDataWSServer(self._on_incoming_event, host=host, port=port)

        # per-profile runtime objects
        self._profile_locks: Dict[str, asyncio.Lock] = {}
        self._message_monitors: Dict[str, MessageMonitor] = {}
        self._message_tasks: Dict[str, asyncio.Task] = {}

        self._shutdown = asyncio.Event()
        
        # Track action counts for ban prevention
        self._action_counts: Dict[str, int] = {}

    def _lock_for(self, profile_id: str) -> asyncio.Lock:
        if profile_id not in self._profile_locks:
            self._profile_locks[profile_id] = asyncio.Lock()
        return self._profile_locks[profile_id]

    async def _on_ban_detected(self, profile_id: str, ban_details: Dict[str, Any], profile_data: Dict[str, Any]) -> None:
        """
        Callback when ban is detected

        Args:
            profile_id: Profile ID that was banned
            ban_details: Details about the ban
            profile_data: Original profile data for recreation
        """
        logger.error(f"[Orchestrator] Ban detected for profile_id={profile_id}")
        
        # Send ban notification to consuming app
        await self.outgoing.send_event("BanDetected", {
            "profile_id": profile_id,
            "ban_details": ban_details,
        }, testing=True)
        
        # Optionally trigger auto-recreation
        # This can be configured per profile
        auto_recreate = profile_data.get("auto_recreate_on_ban", False)
        if auto_recreate:
            logger.info(f"[Orchestrator] Auto-recreating account for profile_id={profile_id}")
            # Close old profile
            await self.device_manager.close_profile(profile_id)
            # Schedule recreation
            asyncio.create_task(self._recreate_account(profile_id, profile_data))

    async def _on_obstacle_detected(self, profile_id: str, obstacle_type, obstacle_details: Dict[str, Any]) -> None:
        """
        Callback when CAPTCHA/obstacle is detected

        Args:
            profile_id: Profile ID where obstacle was detected
            obstacle_type: Type of obstacle
            obstacle_details: Details about the obstacle
        """
        logger.warning(f"[Orchestrator] Obstacle detected: {obstacle_type.value} for profile_id={profile_id}")
        
        # Send obstacle notification to consuming app
        await self.outgoing.send_event("ObstacleDetected", {
            "profile_id": profile_id,
            "obstacle_type": obstacle_type.value,
            "obstacle_details": obstacle_details,
        }, testing=True)

    async def _recreate_account(self, profile_id: str, profile_data: Dict[str, Any]) -> None:
        """
        Recreate account after ban

        Args:
            profile_id: Profile ID
            profile_data: Original profile data
        """
        try:
            logger.info(f"[Orchestrator] Recreating account for profile_id={profile_id}")
            
            # Wait a bit before recreation to avoid immediate re-ban
            await asyncio.sleep(60)
            
            # Trigger account creation
            await self.handle_create_account(profile_id, profile_data, request_id=None)
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error recreating account: {e}")
            await self.outgoing.send_error(profile_id, f"Account recreation failed: {e}")

    async def start(self) -> None:
        logger.info("✅ main.py started")

        # Start outgoing WS client (reconnect loop happens inside client)
        # Start outgoing WS client (method name may differ by implementation)
        if hasattr(self.outgoing, "run_forever"):
            asyncio.create_task(self.outgoing.run_forever(), name="outgoing-ws-client")
        elif hasattr(self.outgoing, "start"):
            asyncio.create_task(self.outgoing.start(), name="outgoing-ws-client")
        elif hasattr(self.outgoing, "connect"):
            asyncio.create_task(self.outgoing.connect(), name="outgoing-ws-client")
        elif hasattr(self.outgoing, "run"):
            asyncio.create_task(self.outgoing.run(), name="outgoing-ws-client")
        else:
            logger.warning("Outgoing WS client has no start method; assuming push-only mode")

        # Start incoming PROFILE_DATA_WS server
        await self.profile_server.start()

        # Wait for shutdown signal
        await self._shutdown.wait()

        await self.stop()

    async def stop(self) -> None:
        logger.info("🛑 Shutting down orchestrator...")

        # Stop message monitors
        for pid, mon in list(self._message_monitors.items()):
            try:
                await mon.stop_monitoring()
            except Exception:
                pass

        # Cancel monitor tasks
        for pid, task in list(self._message_tasks.items()):
            try:
                task.cancel()
            except Exception:
                pass

        try:
            await self.profile_server.stop()
        except Exception:
            pass

        try:
            await self.outgoing.close()
        except Exception:
            pass

        try:
            await self.device_manager.close()
        except Exception:
            pass

        logger.info("✅ Shutdown complete")

    async def request_shutdown(self) -> None:
        self._shutdown.set()

    # -----------------------------
    # Incoming event router
    # -----------------------------
    async def _on_incoming_event(self, raw: Dict[str, Any]) -> None:
        """
        Expected raw format:
        {
          "type": "createAccount" | "setProfile" | "startSwiping" | "sendMessage" | "startMessageMonitor" | "stopMessageMonitor",
          "payload": {...},
          "request_id": "optional"
        }
        """
        event_type = (raw.get("type") or "").strip()
        payload = raw.get("payload") or {}
        request_id = raw.get("request_id") or raw.get("requestId")

        profile_id = str(payload.get("profile_id") or payload.get("profileId") or payload.get("profile_id") or "unknown")

        logger.info(f"📩 Incoming event: type={event_type} profile_id={profile_id} request_id={request_id}")

        # route
        handlers = {
            "createAccount": self.handle_create_account,
            "setProfile": self.handle_set_profile,
            "startSwiping": self.handle_start_swiping,
            "sendMessage": self.handle_send_message,
            "startMessageMonitor": self.handle_start_message_monitor,
            "stopMessageMonitor": self.handle_stop_message_monitor,
        }

        handler = handlers.get(event_type)
        if not handler:
            await self.outgoing.send_error(
                profile_id=profile_id,
                message=f"Unknown event type: {event_type}",
                request_id=request_id,
            )
            return

        # ensure serialized execution per profile (avoid two commands racing one page)
        async with self._lock_for(profile_id):
            try:
                await handler(profile_id, payload, request_id=request_id)
            except Exception as e:
                logger.exception(f"Handler error: {e}")
                await self.outgoing.send_error(
                    profile_id=profile_id,
                    message=str(e),
                    request_id=request_id,
                )

    # -----------------------------
    # Handlers
    # -----------------------------
    async def handle_create_account(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "createAccount:start", payload)

        page = await self.device_manager.get_page(profile_id)
        await self.state.set(profile_id, status="creating_account", last_action="createAccount")

        try:
            # Check for obstacles before starting
            obstacle = await self.captcha_handler.check_and_handle_obstacle(page, profile_id)
            if obstacle:
                logger.warning(f"[Orchestrator] Obstacle detected before account creation: {obstacle}")
                # Continue after human resolves
            
            # Add human-like behavior
            await HumanBehavior.random_scroll(page, max_scroll=1)
            
            creator = ProfileCreator(page, payload, database=None)
            ok = await creator.create_profile()

            if ok:
                # Check for ban after creation
                is_banned = await self.ban_handler.check_and_handle_ban(page, profile_id, payload, recreate=True)
                
                if not is_banned:
                    await self.state.set(profile_id, status="ready", last_action="createAccount", banned=False)
                    await self.outgoing.send_ack(profile_id, action="createAccount", ok=True, request_id=request_id)
                    log_action(profile_id, "createAccount:success", {"url": page.url})
                else:
                    await self.state.set(profile_id, status="banned", last_action="createAccount")
                    log_action(profile_id, "createAccount:banned", {})
            else:
                await safe_screenshot(page, profile_id, "createAccount_failed")
                await self.state.set(profile_id, status="failed", last_action="createAccount")
                await self.outgoing.send_error(profile_id, "Profile creation failed validation", request_id=request_id)
                log_action(profile_id, "createAccount:failed", {})

        except Exception as e:
            await safe_screenshot(page, profile_id, "createAccount_exception")
            await self.state.set(profile_id, status="error", last_action="createAccount")
            await self.outgoing.send_error(profile_id, f"CreateAccount error: {e}", request_id=request_id)
            log_action(profile_id, "createAccount:error", {"error": str(e)})

    async def handle_set_profile(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "setProfile:start", payload)

        page = await self.device_manager.get_page(profile_id)
        await self.state.set(profile_id, status="editing_profile", last_action="setProfile")

        try:
            editor = ProfileEditor(page, payload, database=None)
            ok = await editor.update_profile()

            if ok:
                await self.state.set(profile_id, status="ready", last_action="setProfile")
                await self.outgoing.send_ack(profile_id, action="setProfile", ok=True, request_id=request_id)
            else:
                await safe_screenshot(page, profile_id, "setProfile_failed")
                await self.state.set(profile_id, status="failed", last_action="setProfile")
                await self.outgoing.send_error(profile_id, "Profile edit failed validation", request_id=request_id)

        except Exception as e:
            await safe_screenshot(page, profile_id, "setProfile_exception")
            await self.state.set(profile_id, status="error", last_action="setProfile")
            await self.outgoing.send_error(profile_id, f"SetProfile error: {e}", request_id=request_id)

    async def handle_start_swiping(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "startSwiping:start", payload)

        page = await self.device_manager.get_page(profile_id)

        # preferences can be nested or flat
        preferences = payload.get("preferences") or payload.get("swiping_preferences") or payload.get("swipingPreferences") or {}

        # DB: if you don’t have real db yet, keep None and SwipeManager should accept it
        # If your SwipeManager requires a Database instance, wire it here.
        db = getattr(self, "database", None)

        await self.state.set(profile_id, status="swiping", last_action="startSwiping")

        try:
            # Check for obstacles
            obstacle = await self.captcha_handler.check_and_handle_obstacle(page, profile_id)
            
            # Check for ban before swiping
            is_banned = await self.ban_handler.check_and_handle_ban(page, profile_id, payload, recreate=False)
            if is_banned:
                return
            
            swipe_manager = SwipeManager(page, preferences, db, outgoing_client=self.outgoing)  # Pass outgoing client
            await swipe_manager.start_swiping(profile_id)

            # Check for ban after swiping
            is_banned = await self.ban_handler.check_and_handle_ban(page, profile_id, payload, recreate=True)
            
            if not is_banned:
                await self.state.set(profile_id, status="ready", last_action="startSwiping")
                await self.outgoing.send_ack(profile_id, action="startSwiping", ok=True, request_id=request_id)
                log_action(profile_id, "startSwiping:success", {})

        except Exception as e:
            await safe_screenshot(page, profile_id, "startSwiping_exception")
            await self.state.set(profile_id, status="error", last_action="startSwiping")
            await self.outgoing.send_error(profile_id, f"Swiping error: {e}", request_id=request_id)
            log_action(profile_id, "startSwiping:error", {"error": str(e)})

    async def handle_start_message_monitor(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "startMessageMonitor:start", payload)

        page = await self.device_manager.get_page(profile_id)

        # start once
        if profile_id in self._message_tasks and not self._message_tasks[profile_id].done():
            await self.outgoing.send_ack(profile_id, action="startMessageMonitor", ok=True, request_id=request_id)
            return

        await self.state.set(profile_id, status="monitoring_messages", last_action="startMessageMonitor")

        try:
            # MessageMonitor expects a websocket_server-like object with send_message_data()
            # Your outgoing client exposes sending functions, so we pass a thin adapter.
            monitor = MessageMonitor(page, profile_id, self.outgoing.get_server_adapter())
            self._message_monitors[profile_id] = monitor

            task = asyncio.create_task(monitor.start_monitoring(), name=f"message-monitor:{profile_id}")
            self._message_tasks[profile_id] = task

            await self.outgoing.send_ack(profile_id, action="startMessageMonitor", ok=True, request_id=request_id)

        except Exception as e:
            await safe_screenshot(page, profile_id, "startMessageMonitor_exception")
            await self.state.set(profile_id, status="error", last_action="startMessageMonitor")
            await self.outgoing.send_error(profile_id, f"Message monitor error: {e}", request_id=request_id)

    async def handle_stop_message_monitor(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "stopMessageMonitor:start", payload)

        mon = self._message_monitors.get(profile_id)
        if mon:
            try:
                await mon.stop_monitoring()
            except Exception:
                pass

        task = self._message_tasks.get(profile_id)
        if task:
            try:
                task.cancel()
            except Exception:
                pass

        await self.state.set(profile_id, status="ready", last_action="stopMessageMonitor")
        await self.outgoing.send_ack(profile_id, action="stopMessageMonitor", ok=True, request_id=request_id)

    async def handle_send_message(self, profile_id: str, payload: Dict[str, Any], request_id: Optional[str] = None) -> None:
        log_action(profile_id, "sendMessage:start", payload)

        page = await self.device_manager.get_page(profile_id)
        await self.state.set(profile_id, status="sending_message", last_action="sendMessage")

        conversation_id = str(payload.get("conversation_id") or payload.get("conversationId") or "")
        message_text = str(payload.get("message") or payload.get("text") or "")

        if not message_text:
            await self.outgoing.send_error(profile_id, "sendMessage: missing message text", request_id=request_id)
            return

        try:
            # Prefer existing monitor if running (it has sender wired)
            mon = self._message_monitors.get(profile_id)
            if mon:
                ok = await mon.send_message(conversation_id, message_text)
            else:
                # Create a lightweight sender via monitor object (no loop)
                monitor = MessageMonitor(page, profile_id, self.outgoing.get_server_adapter())
                ok = await monitor.send_message(conversation_id, message_text)

            if ok:
                await self.state.set(profile_id, status="ready", last_action="sendMessage")
                await self.outgoing.send_ack(profile_id, action="sendMessage", ok=True, request_id=request_id)
            else:
                await safe_screenshot(page, profile_id, "sendMessage_failed")
                await self.state.set(profile_id, status="failed", last_action="sendMessage")
                await self.outgoing.send_error(profile_id, "sendMessage failed", request_id=request_id)

        except Exception as e:
            await safe_screenshot(page, profile_id, "sendMessage_exception")
            await self.state.set(profile_id, status="error", last_action="sendMessage")
            await self.outgoing.send_error(profile_id, f"sendMessage error: {e}", request_id=request_id)


async def main():
    config = RuntimeConfig()
    orch = Orchestrator(config)

    loop = asyncio.get_running_loop()

    def _sig(*_):
        logger.info("Signal received. Shutting down...")
        asyncio.create_task(orch.request_shutdown())

    for s in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(s, _sig)
        except NotImplementedError:
            # Windows sometimes doesn't allow this the same way
            pass

    await orch.start()


if __name__ == "__main__":
    asyncio.run(main())
