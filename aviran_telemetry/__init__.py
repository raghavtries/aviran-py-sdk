"""Aviran Telemetry SDK for Python - Monitor any AI agent vendor."""

from .client import TelemetryClient
from .models import (
    EventType,
    Role,
    Channel,
    CallOutcome,
    TelemetryEvent,
    TelemetryCall,
)
from .decorators import track_call, track_turn, track_error

__version__ = "0.1.0"

__all__ = [
    "TelemetryClient",
    "EventType",
    "Role",
    "Channel",
    "CallOutcome",
    "TelemetryEvent",
    "TelemetryCall",
    "track_call",
    "track_turn",
    "track_error",
]