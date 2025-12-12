"""
src/core/event_bus.py

Helpers:
- parse/build events
- consistent envelopes for incoming/outgoing WS messages
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .models import IncomingEvent, OutgoingEvent


def parse_raw_message(raw: str) -> Dict[str, Any]:
    """
    Parse raw text from WebSocket into dict.
    Raises json.JSONDecodeError if invalid.
    """
    return json.loads(raw)


def normalize_incoming_message(msg: Dict[str, Any]) -> IncomingEvent:
    """
    Convert dict into IncomingEvent model (accepts extra fields).
    """
    return IncomingEvent(**msg)


def build_outgoing_event(endpoint: str, payload: Optional[Dict[str, Any]] = None, testing: bool = True) -> Dict[str, Any]:
    """
    Build a standard outgoing dict envelope.
    """
    ev = OutgoingEvent(endpoint=endpoint, payload=payload or {}, testing=testing)
    return ev.model_dump()


def build_ack(request_id: Optional[str] = None, testing: bool = True, status: str = "received", details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Standard ACK event.
    """
    payload: Dict[str, Any] = {"status": status}
    if request_id:
        payload["requestId"] = request_id
    if details:
        payload["details"] = details
    return build_outgoing_event("Ack", payload=payload, testing=testing)


def build_error(error: str, where: Optional[str] = None, request_id: Optional[str] = None, testing: bool = True, details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Standard Error event.
    """
    payload: Dict[str, Any] = {"error": error}
    if where:
        payload["where"] = where
    if request_id:
        payload["requestId"] = request_id
    if details:
        payload["details"] = details
    return build_outgoing_event("Error", payload=payload, testing=testing)


def dumps_event(data: Dict[str, Any]) -> str:
    """
    JSON serialize event dict.
    """
    return json.dumps(data, ensure_ascii=False)
