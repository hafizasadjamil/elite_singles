"""
src/core/models.py

Pydantic models for:
- Incoming events: createAccount, setProfile, sendMessage
- Core types: IClient, SwipingPreferences
- Outgoing envelopes: standard event format
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field, ConfigDict


# ----------------------------
# Core nested models (minimal + extensible)
# ----------------------------

class AgeRange(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lower: int
    upper: int


class PreferredLocation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    radius: int = Field(..., description="Radius in km or miles depending on app; keep as int.")
    lat: float
    lng: float
    address: Optional[str] = None


class Address(BaseModel):
    model_config = ConfigDict(extra="ignore")

    addressLine1: Optional[str] = None
    addressLine2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postalCode: Optional[str] = None
    country: Optional[str] = None


class DatingPreferences(BaseModel):
    """
    Keep this very flexible for now; you can expand as per spec later.
    """
    model_config = ConfigDict(extra="allow")

    age: Optional[AgeRange] = None


class IClient(BaseModel):
    """
    Represents the client profile + preferences coming from Control App.

    We keep extra fields allowed because the PDF spec may contain many attributes.
    This prevents breaking on unknown fields and lets you forward them via extras.
    """
    model_config = ConfigDict(extra="allow")

    # Identity
    firstName: Optional[str] = None
    lastName: Optional[str] = None
    email: Optional[str] = None
    username: Optional[str] = None

    # Demographics / dating
    birthDate: Optional[datetime] = None
    gender: Optional[Literal["man", "woman", "any"]] = None
    interestedIn: Optional[Literal["man", "woman", "any"]] = None

    # Location
    preferredLocations: Optional[List[PreferredLocation]] = None
    address: Optional[Address] = None

    # Preferences / policies
    acceptedConditions: Optional[bool] = None
    datingPreferences: Optional[DatingPreferences] = None

    # If you want a safe place to store unknown keys, you can use extras in your mapping layer.
    # NOTE: because extra="allow", unknown fields will still be accepted and accessible directly.


class SwipingPreferences(BaseModel):
    """
    Swiping behavior settings.
    """
    model_config = ConfigDict(extra="ignore")

    swipesPerMinutes: int = 10
    doSwipesEveryDay: bool = True
    personalizedSwipe: bool = True
    randomLeftSwipesPerHundredSwipes: int = 0
    maxSwipesPerDay: int = 100
    humanlikeRandomization: bool = True


# ----------------------------
# Incoming payload models
# ----------------------------

class CreateAccountPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    client: IClient
    requestId: str
    controlAppPersonId: str
    swipingPreferences: SwipingPreferences


class SetProfilePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    client: IClient


class SendMessagePayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    clientId: str
    controlAppPersonId: str
    datingAppPersonName: str
    message: str


# ----------------------------
# Incoming event envelope
# ----------------------------

IncomingEndpoint = Literal["createAccount", "setProfile", "sendMessage"]


class IncomingEvent(BaseModel):
    """
    Generic event envelope for incoming WS messages.
    Accepts either `endpoint` or `event` field (some systems use event).
    """
    model_config = ConfigDict(extra="allow")

    endpoint: Optional[str] = None
    event: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    testing: Optional[bool] = True

    def resolved_endpoint(self) -> Optional[str]:
        return self.endpoint or self.event


# ----------------------------
# Outgoing event envelope (standard)
# ----------------------------

class OutgoingEvent(BaseModel):
    """
    Standard outgoing message format.
    """
    model_config = ConfigDict(extra="ignore")

    endpoint: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    testing: bool = True


# Optional helpers for typed outgoing payloads (use later)
class AckPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str = "received"
    requestId: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class ErrorPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")

    error: str
    where: Optional[str] = None
    requestId: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
