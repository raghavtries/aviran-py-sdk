"""Data models for Aviran Telemetry SDK."""

from enum import Enum
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from datetime import datetime
import time


class EventType(str, Enum):
    """Types of telemetry events."""
    CALL_STARTED = "call_started"
    TURN = "turn"
    CALL_ENDED = "call_ended"
    ERROR = "error"
    TOOL_CALLED = "tool_called"
    METRIC = "metric"
    WORKFLOW_TRANSITION = "workflow_transition"


class Role(str, Enum):
    """Roles in a conversation."""
    AGENT = "agent"
    PATIENT = "patient"
    STAFF = "staff"
    SYSTEM = "system"
    USER = "user"


class Channel(str, Enum):
    """Communication channels."""
    PHONE = "phone"
    WEB = "web"
    WHATSAPP = "whatsapp"
    SMS = "sms"
    EMAIL = "email"
    CHAT = "chat"


class CallOutcome(str, Enum):
    """Outcomes of a call."""
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    ABANDONED = "abandoned"
    TRANSFERRED = "transferred"
    PENDING = "pending"


@dataclass
class TelemetryEvent:
    """Represents a single telemetry event."""

    agent_id: str
    organization_id: str
    call_id: str
    event_type: EventType
    session_id: Optional[str] = None
    timestamp: Optional[float] = None
    role: Optional[Role] = None
    text: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    latency_ms: Optional[float] = None
    token_count: Optional[int] = None
    cost_usd: Optional[float] = None

    def __post_init__(self):
        """Set default timestamp if not provided."""
        if self.timestamp is None:
            self.timestamp = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API submission."""
        return {
            "agent_id": self.agent_id,
            "organization_id": self.organization_id,
            "call_id": self.call_id,
            "session_id": self.session_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "role": self.role.value if self.role else None,
            "text": self.text,
            "metadata": self.metadata,
            "latency_ms": self.latency_ms,
            "token_count": self.token_count,
            "cost_usd": self.cost_usd,
        }


@dataclass
class TelemetryCall:
    """Represents call-level information."""

    call_id: str
    organization_id: str
    agent_id: str
    workflow: Optional[str] = None
    session_id: Optional[str] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    outcome: Optional[CallOutcome] = None
    extracted_data: Dict[str, Any] = field(default_factory=dict)
    events: List[TelemetryEvent] = field(default_factory=list)

    def __post_init__(self):
        """Set default started_at if not provided."""
        if self.started_at is None:
            self.started_at = datetime.utcnow()

    def add_event(self, event: TelemetryEvent) -> None:
        """Add an event to this call."""
        self.events.append(event)

    def end(self, outcome: CallOutcome = CallOutcome.SUCCESS) -> None:
        """Mark the call as ended."""
        self.ended_at = datetime.utcnow()
        self.outcome = outcome

    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate call duration in seconds."""
        if self.started_at and self.ended_at:
            return (self.ended_at - self.started_at).total_seconds()
        return None

    @property
    def total_cost(self) -> float:
        """Calculate total cost from all events."""
        return sum(e.cost_usd or 0 for e in self.events)

    @property
    def total_tokens(self) -> int:
        """Calculate total tokens from all events."""
        return sum(e.token_count or 0 for e in self.events)