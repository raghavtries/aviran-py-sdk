"""Telemetry client for sending events to Aviran API."""

import asyncio
import json
import time
from typing import Optional, Dict, Any, List, Union
from datetime import datetime
import requests
from concurrent.futures import ThreadPoolExecutor
import threading
from queue import Queue, Empty
import logging

from .models import TelemetryEvent, TelemetryCall, EventType, Role, CallOutcome, Channel


logger = logging.getLogger("aviran_telemetry")


class TelemetryClient:
    """Client for sending telemetry events to Aviran API."""

    def __init__(
        self,
        api_key: str,
        api_url: str = "https://api.aviran.io",
        organization_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        batch_size: int = 100,
        flush_interval: float = 5.0,
        async_mode: bool = True,
        debug: bool = False,
    ):
        """
        Initialize the telemetry client.

        Args:
            api_key: Your Aviran API key (format: avr_...)
            api_url: Base URL of Aviran API
            organization_id: Your organization ID
            agent_id: Default agent ID for events
            batch_size: Number of events to batch before sending
            flush_interval: Seconds between automatic flushes
            async_mode: Whether to send events asynchronously
            debug: Enable debug logging
        """
        self.api_key = api_key
        self.api_url = api_url.rstrip("/")
        self.organization_id = organization_id
        self.agent_id = agent_id
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.async_mode = async_mode
        self.debug = debug

        # Setup logging
        if debug:
            logging.basicConfig(level=logging.DEBUG)

        # Event queue for async sending
        self.event_queue = Queue()
        self.batch_queue = []
        self.last_flush = time.time()

        # Background thread for async sending
        if async_mode:
            self.executor = ThreadPoolExecutor(max_workers=2)
            self.stop_event = threading.Event()
            self.flush_thread = threading.Thread(target=self._flush_worker, daemon=True)
            self.flush_thread.start()

        # Active calls tracking
        self.active_calls: Dict[str, TelemetryCall] = {}

    def _flush_worker(self):
        """Background worker to flush events periodically."""
        while not self.stop_event.is_set():
            try:
                # Check if it's time to flush
                if (
                    len(self.batch_queue) >= self.batch_size
                    or time.time() - self.last_flush >= self.flush_interval
                ):
                    if self.batch_queue:
                        self._send_batch(self.batch_queue.copy())
                        self.batch_queue.clear()
                        self.last_flush = time.time()

                # Process queued events
                try:
                    event = self.event_queue.get(timeout=0.1)
                    self.batch_queue.append(event)
                except Empty:
                    pass

            except Exception as e:
                logger.error(f"Error in flush worker: {e}")

    def _send_batch(self, events: List[Dict[str, Any]]) -> bool:
        """Send a batch of events to the API."""
        try:
            response = requests.post(
                f"{self.api_url}/v1/telemetry/batch",
                json={"events": events},
                headers={"X-API-Key": self.api_key},
                timeout=10,
            )
            response.raise_for_status()
            if self.debug:
                logger.debug(f"Successfully sent {len(events)} events")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send batch: {e}")
            return False

    def _send_single(self, event: Dict[str, Any]) -> bool:
        """Send a single event to the API."""
        try:
            response = requests.post(
                f"{self.api_url}/v1/telemetry",
                json=event,
                headers={"X-API-Key": self.api_key},
                timeout=5,
            )
            response.raise_for_status()
            if self.debug:
                logger.debug(f"Successfully sent event: {event.get('event_type')}")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to send event: {e}")
            return False

    def send_event(
        self,
        event: Union[TelemetryEvent, Dict[str, Any]],
        immediate: bool = False,
    ) -> bool:
        """
        Send a telemetry event.

        Args:
            event: Event to send (TelemetryEvent object or dict)
            immediate: Send immediately without batching

        Returns:
            True if event was queued/sent successfully
        """
        # Convert to dict if needed
        if isinstance(event, TelemetryEvent):
            event_dict = event.to_dict()
        else:
            event_dict = event

        # Apply defaults
        if self.organization_id and "organization_id" not in event_dict:
            event_dict["organization_id"] = self.organization_id
        if self.agent_id and "agent_id" not in event_dict:
            event_dict["agent_id"] = self.agent_id

        # Send immediately or queue
        if immediate or not self.async_mode:
            return self._send_single(event_dict)
        else:
            self.event_queue.put(event_dict)
            return True

    def start_call(
        self,
        call_id: str,
        workflow: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> TelemetryCall:
        """
        Start tracking a new call.

        Args:
            call_id: Unique identifier for the call
            workflow: Workflow being executed (e.g., "appointment_booking")
            session_id: Session ID for grouping related calls
            metadata: Additional metadata for the call

        Returns:
            TelemetryCall object for tracking the call
        """
        call = TelemetryCall(
            call_id=call_id,
            organization_id=self.organization_id,
            agent_id=self.agent_id,
            workflow=workflow,
            session_id=session_id,
        )

        self.active_calls[call_id] = call

        # Send call_started event
        event = TelemetryEvent(
            agent_id=self.agent_id,
            organization_id=self.organization_id,
            call_id=call_id,
            session_id=session_id,
            event_type=EventType.CALL_STARTED,
            metadata=metadata or {"workflow": workflow} if workflow else {},
        )

        self.send_event(event)
        call.add_event(event)

        return call

    def end_call(
        self,
        call_id: str,
        outcome: CallOutcome = CallOutcome.SUCCESS,
        extracted_data: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        End a call and send final event.

        Args:
            call_id: ID of the call to end
            outcome: Outcome of the call
            extracted_data: Data extracted during the call
            metadata: Additional metadata

        Returns:
            True if successful
        """
        call = self.active_calls.get(call_id)
        if not call:
            logger.warning(f"Call {call_id} not found in active calls")
            # Create a minimal call object
            call = TelemetryCall(
                call_id=call_id,
                organization_id=self.organization_id,
                agent_id=self.agent_id,
            )

        call.end(outcome)
        if extracted_data:
            call.extracted_data.update(extracted_data)

        # Send call_ended event
        event = TelemetryEvent(
            agent_id=self.agent_id,
            organization_id=self.organization_id,
            call_id=call_id,
            session_id=call.session_id,
            event_type=EventType.CALL_ENDED,
            metadata={
                "outcome": outcome.value,
                "duration_seconds": call.duration_seconds,
                "total_cost": call.total_cost,
                "total_tokens": call.total_tokens,
                "extracted_data": call.extracted_data,
                **(metadata or {}),
            },
        )

        self.send_event(event)

        # Clean up
        if call_id in self.active_calls:
            del self.active_calls[call_id]

        return True

    def track_turn(
        self,
        call_id: str,
        role: Role,
        text: str,
        latency_ms: Optional[float] = None,
        token_count: Optional[int] = None,
        cost_usd: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Track a conversation turn.

        Args:
            call_id: ID of the call
            role: Role of the speaker
            text: Text of the utterance
            latency_ms: Response latency in milliseconds
            token_count: Number of tokens used
            cost_usd: Cost in USD
            metadata: Additional metadata

        Returns:
            True if successful
        """
        event = TelemetryEvent(
            agent_id=self.agent_id,
            organization_id=self.organization_id,
            call_id=call_id,
            event_type=EventType.TURN,
            role=role,
            text=text,
            latency_ms=latency_ms,
            token_count=token_count,
            cost_usd=cost_usd,
            metadata=metadata or {},
        )

        # Add to call if being tracked
        call = self.active_calls.get(call_id)
        if call:
            call.add_event(event)

        return self.send_event(event)

    def track_error(
        self,
        call_id: str,
        error_code: str,
        error_message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Track an error event.

        Args:
            call_id: ID of the call
            error_code: Error code
            error_message: Error message
            metadata: Additional metadata

        Returns:
            True if successful
        """
        event = TelemetryEvent(
            agent_id=self.agent_id,
            organization_id=self.organization_id,
            call_id=call_id,
            event_type=EventType.ERROR,
            metadata={
                "error_code": error_code,
                "error_message": error_message,
                **(metadata or {}),
            },
        )

        # Add to call if being tracked
        call = self.active_calls.get(call_id)
        if call:
            call.add_event(event)

        return self.send_event(event)

    def track_tool_call(
        self,
        call_id: str,
        tool_name: str,
        tool_args: Optional[Dict[str, Any]] = None,
        tool_result: Optional[Dict[str, Any]] = None,
        latency_ms: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """
        Track a tool/function call.

        Args:
            call_id: ID of the call
            tool_name: Name of the tool called
            tool_args: Arguments passed to the tool
            tool_result: Result from the tool
            latency_ms: Tool execution time
            metadata: Additional metadata

        Returns:
            True if successful
        """
        event = TelemetryEvent(
            agent_id=self.agent_id,
            organization_id=self.organization_id,
            call_id=call_id,
            event_type=EventType.TOOL_CALLED,
            latency_ms=latency_ms,
            metadata={
                "tool_name": tool_name,
                "tool_args": tool_args or {},
                "tool_result": tool_result or {},
                **(metadata or {}),
            },
        )

        # Add to call if being tracked
        call = self.active_calls.get(call_id)
        if call:
            call.add_event(event)

        return self.send_event(event)

    def flush(self) -> bool:
        """
        Force flush all pending events.

        Returns:
            True if successful
        """
        if self.batch_queue:
            return self._send_batch(self.batch_queue.copy())
        return True

    def close(self):
        """Close the client and flush remaining events."""
        if self.async_mode:
            self.stop_event.set()
            self.flush()
            if hasattr(self, "flush_thread"):
                self.flush_thread.join(timeout=5)
            if hasattr(self, "executor"):
                self.executor.shutdown(wait=True)

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()