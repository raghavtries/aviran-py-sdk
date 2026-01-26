"""Decorators for automatic telemetry tracking."""

import functools
import time
import traceback
import uuid
from typing import Optional, Callable, Any

from .client import TelemetryClient
from .models import EventType, Role, CallOutcome


# Global client instance (set by user)
_global_client: Optional[TelemetryClient] = None


def set_client(client: TelemetryClient):
    """Set the global telemetry client."""
    global _global_client
    _global_client = client


def get_client() -> Optional[TelemetryClient]:
    """Get the global telemetry client."""
    return _global_client


def track_call(
    workflow: Optional[str] = None,
    extract_call_id: Optional[Callable] = None,
    extract_data: Optional[Callable] = None,
):
    """
    Decorator to track a function as a call.

    Args:
        workflow: Workflow name for the call
        extract_call_id: Function to extract call_id from args/kwargs
        extract_data: Function to extract data from the result

    Example:
        @track_call(workflow="appointment_booking")
        def book_appointment(patient_id, date):
            # Your booking logic
            return {"appointment_id": "123"}
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            client = get_client()
            if not client:
                return func(*args, **kwargs)

            # Extract or generate call_id
            if extract_call_id:
                call_id = extract_call_id(args, kwargs)
            else:
                call_id = kwargs.get("call_id", str(uuid.uuid4()))

            # Start call
            call = client.start_call(
                call_id=call_id,
                workflow=workflow or func.__name__,
                metadata={
                    "function": func.__name__,
                    "module": func.__module__,
                },
            )

            try:
                # Execute function
                start_time = time.time()
                result = func(*args, **kwargs)
                latency_ms = (time.time() - start_time) * 1000

                # Extract data from result
                extracted = {}
                if extract_data:
                    extracted = extract_data(result) or {}

                # End call successfully
                client.end_call(
                    call_id=call_id,
                    outcome=CallOutcome.SUCCESS,
                    extracted_data=extracted,
                    metadata={"latency_ms": latency_ms},
                )

                return result

            except Exception as e:
                # Track error
                client.track_error(
                    call_id=call_id,
                    error_code=type(e).__name__,
                    error_message=str(e),
                    metadata={"traceback": traceback.format_exc()},
                )

                # End call as failed
                client.end_call(
                    call_id=call_id,
                    outcome=CallOutcome.FAILED,
                    metadata={"error": str(e)},
                )

                raise

        return wrapper

    return decorator


def track_turn(
    role: Role = Role.AGENT,
    extract_text: Optional[Callable] = None,
):
    """
    Decorator to track a function as a conversation turn.

    Args:
        role: Role of the speaker
        extract_text: Function to extract text from args/result

    Example:
        @track_turn(role=Role.AGENT)
        def respond_to_user(call_id, user_input):
            response = generate_response(user_input)
            return response
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            client = get_client()
            if not client:
                return func(*args, **kwargs)

            # Get call_id
            call_id = kwargs.get("call_id")
            if not call_id and len(args) > 0:
                call_id = args[0]

            if not call_id:
                return func(*args, **kwargs)

            try:
                # Execute function
                start_time = time.time()
                result = func(*args, **kwargs)
                latency_ms = (time.time() - start_time) * 1000

                # Extract text
                if extract_text:
                    text = extract_text(args, kwargs, result)
                else:
                    text = str(result)

                # Track turn
                client.track_turn(
                    call_id=call_id,
                    role=role,
                    text=text,
                    latency_ms=latency_ms,
                    metadata={
                        "function": func.__name__,
                    },
                )

                return result

            except Exception as e:
                # Track error
                client.track_error(
                    call_id=call_id,
                    error_code=f"{func.__name__}_error",
                    error_message=str(e),
                )
                raise

        return wrapper

    return decorator


def track_error(
    error_code: Optional[str] = None,
    include_traceback: bool = True,
):
    """
    Decorator to automatically track errors.

    Args:
        error_code: Custom error code (defaults to exception class name)
        include_traceback: Whether to include full traceback

    Example:
        @track_error(error_code="CALENDAR_API_ERROR")
        def check_availability(call_id, date):
            # Your logic that might fail
            pass
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            client = get_client()

            # Get call_id
            call_id = kwargs.get("call_id")
            if not call_id and len(args) > 0:
                call_id = args[0]

            try:
                return func(*args, **kwargs)
            except Exception as e:
                if client and call_id:
                    metadata = {
                        "function": func.__name__,
                        "module": func.__module__,
                    }

                    if include_traceback:
                        metadata["traceback"] = traceback.format_exc()

                    client.track_error(
                        call_id=call_id,
                        error_code=error_code or type(e).__name__,
                        error_message=str(e),
                        metadata=metadata,
                    )
                raise

        return wrapper

    return decorator


def track_tool(tool_name: Optional[str] = None):
    """
    Decorator to track tool/function calls.

    Args:
        tool_name: Name of the tool (defaults to function name)

    Example:
        @track_tool("calendar_api")
        def book_slot(call_id, date, time):
            # Your tool logic
            return {"slot_id": "456"}
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            client = get_client()
            if not client:
                return func(*args, **kwargs)

            # Get call_id
            call_id = kwargs.get("call_id")
            if not call_id and len(args) > 0:
                call_id = args[0]

            if not call_id:
                return func(*args, **kwargs)

            # Prepare tool args (exclude call_id)
            tool_args = dict(kwargs)
            tool_args.pop("call_id", None)

            try:
                # Execute function
                start_time = time.time()
                result = func(*args, **kwargs)
                latency_ms = (time.time() - start_time) * 1000

                # Track tool call
                client.track_tool_call(
                    call_id=call_id,
                    tool_name=tool_name or func.__name__,
                    tool_args=tool_args,
                    tool_result={"result": result} if result else None,
                    latency_ms=latency_ms,
                )

                return result

            except Exception as e:
                # Track tool error
                client.track_tool_call(
                    call_id=call_id,
                    tool_name=tool_name or func.__name__,
                    tool_args=tool_args,
                    tool_result={
                        "status": "error",
                        "error": str(e),
                    },
                )
                raise

        return wrapper

    return decorator