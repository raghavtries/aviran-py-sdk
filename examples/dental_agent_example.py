"""
Example: Dental Voice Agent Integration with Aviran Telemetry

This example shows how to integrate Aviran telemetry with a dental appointment
booking voice agent, similar to what you might build with Vapi, Bland, or custom solutions.
"""

import time
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

from aviran_telemetry import (
    TelemetryClient,
    EventType,
    Role,
    Channel,
    CallOutcome,
    set_client,
    track_call,
    track_turn,
    track_tool,
    track_error,
)


# Initialize Aviran telemetry client
telemetry = TelemetryClient(
    api_key="avr_your_api_key_here",  # Get from Aviran dashboard
    organization_id="darshan_dental",   # Your dental clinic ID
    agent_id="dental_receptionist_v1",  # Your agent identifier
    batch_size=50,                      # Send events in batches
    async_mode=True,                    # Non-blocking
)

# Set as global for decorators
set_client(telemetry)


class DentalReceptionistAgent:
    """Simulated dental receptionist voice agent."""

    def __init__(self):
        self.telemetry = telemetry
        self.appointments = {}  # Simple in-memory storage

    def handle_incoming_call(self, phone_number: str) -> str:
        """
        Main entry point for handling a patient call.
        """
        call_id = f"call_{uuid.uuid4().hex[:8]}"

        # Start telemetry tracking
        self.telemetry.start_call(
            call_id=call_id,
            workflow="appointment_booking",
            metadata={
                "channel": Channel.PHONE.value,
                "language": "en-US",
                "phone_number": phone_number,
                "clinic_location": "Mumbai",
            }
        )

        try:
            # Initial greeting
            greeting = self._greet_patient(call_id)

            # Get patient intent
            intent = self._understand_intent(call_id, "I need to book an appointment")

            if intent == "appointment_booking":
                result = self._handle_appointment_booking(call_id)
            elif intent == "appointment_cancellation":
                result = self._handle_cancellation(call_id)
            else:
                result = self._handle_general_inquiry(call_id)

            # End call successfully
            self.telemetry.end_call(
                call_id=call_id,
                outcome=CallOutcome.SUCCESS,
                extracted_data=result.get("extracted_data", {})
            )

            return result.get("message", "Call completed")

        except Exception as e:
            # Track error and end call as failed
            self.telemetry.track_error(
                call_id=call_id,
                error_code="CALL_FAILED",
                error_message=str(e)
            )
            self.telemetry.end_call(
                call_id=call_id,
                outcome=CallOutcome.FAILED,
                metadata={"error": str(e)}
            )
            raise

    @track_turn(role=Role.AGENT)
    def _greet_patient(self, call_id: str) -> str:
        """Greet the patient."""
        time.sleep(0.1)  # Simulate processing
        return "Hello! Thank you for calling Darshan Dental. How can I help you today?"

    @track_turn(role=Role.AGENT)
    def _understand_intent(self, call_id: str, user_input: str) -> str:
        """Understand what the patient wants."""

        # Track user input first
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.PATIENT,
            text=user_input
        )

        # Simulate intent detection (in real app, use NLU)
        time.sleep(0.2)

        if "book" in user_input.lower() or "appointment" in user_input.lower():
            return "appointment_booking"
        elif "cancel" in user_input.lower():
            return "appointment_cancellation"
        else:
            return "general_inquiry"

    def _handle_appointment_booking(self, call_id: str) -> Dict[str, Any]:
        """Handle the appointment booking flow."""

        # Ask for preferred date
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text="I'd be happy to help you book an appointment. What day works best for you?",
            latency_ms=150
        )

        # Simulate patient response
        patient_date = "next Tuesday"
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.PATIENT,
            text=patient_date
        )

        # Check availability
        available_slots = self._check_calendar(call_id, "2025-11-24")

        # Offer time slots
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text=f"I have slots available at {', '.join(available_slots)}. Which time would you prefer?",
            latency_ms=200
        )

        # Patient selects time
        selected_time = "2 PM"
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.PATIENT,
            text=selected_time
        )

        # Get patient information
        patient_info = self._collect_patient_info(call_id)

        # Book the appointment
        appointment_id = self._book_appointment(
            call_id=call_id,
            date="2025-11-24",
            time="14:00",
            patient_info=patient_info
        )

        # Confirm booking
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text=f"Perfect! I've booked your appointment for Tuesday, November 24th at 2 PM. "
                 f"Your confirmation number is {appointment_id}. "
                 f"We'll send a reminder to {patient_info['phone']}. Is there anything else I can help you with?",
            latency_ms=250,
            token_count=45,
            cost_usd=0.001
        )

        return {
            "message": "Appointment booked successfully",
            "extracted_data": {
                "appointment_id": appointment_id,
                "appointment_date": "2025-11-24",
                "appointment_time": "14:00",
                "patient_name": patient_info["name"],
                "patient_phone": patient_info["phone"],
                "patient_email": patient_info.get("email"),
                "reason": "Regular checkup",
                "estimated_duration": 30,
            }
        }

    @track_tool("calendar_api")
    def _check_calendar(self, call_id: str, date: str) -> list:
        """Check available appointment slots."""
        # Simulate calendar API call
        time.sleep(0.3)

        # Return available slots
        return ["10 AM", "11 AM", "2 PM", "3:30 PM"]

    def _collect_patient_info(self, call_id: str) -> Dict[str, Any]:
        """Collect patient information."""

        # Ask for name
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text="May I have your name, please?",
            latency_ms=100
        )

        name = "John Doe"
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.PATIENT,
            text=name
        )

        # Ask for phone
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text="And what's the best phone number to reach you?",
            latency_ms=100
        )

        phone = "555-0123"
        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.PATIENT,
            text=phone
        )

        # Validate phone number
        self._validate_phone(call_id, phone)

        return {
            "name": name,
            "phone": phone,
            "email": "john.doe@example.com"
        }

    @track_tool("phone_validator")
    def _validate_phone(self, call_id: str, phone: str) -> bool:
        """Validate phone number format."""
        # Simple validation
        import re
        pattern = r'^\d{3}-\d{4}$|^\d{10}$'
        return bool(re.match(pattern, phone.replace("-", "")))

    @track_tool("appointment_system")
    def _book_appointment(
        self,
        call_id: str,
        date: str,
        time: str,
        patient_info: Dict[str, Any]
    ) -> str:
        """Book the appointment in the system."""
        # Simulate booking
        time.sleep(0.5)

        appointment_id = f"APT{uuid.uuid4().hex[:6].upper()}"
        self.appointments[appointment_id] = {
            "date": date,
            "time": time,
            "patient": patient_info,
            "status": "confirmed",
            "created_at": datetime.utcnow().isoformat()
        }

        # Track tool success
        return appointment_id

    def _handle_cancellation(self, call_id: str) -> Dict[str, Any]:
        """Handle appointment cancellation."""

        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text="I can help you cancel your appointment. May I have your confirmation number?",
            latency_ms=150
        )

        # Simulate cancellation flow...
        return {
            "message": "Appointment cancelled",
            "extracted_data": {"action": "cancellation"}
        }

    def _handle_general_inquiry(self, call_id: str) -> Dict[str, Any]:
        """Handle general inquiries."""

        self.telemetry.track_turn(
            call_id=call_id,
            role=Role.AGENT,
            text="I'd be happy to help with your question. What would you like to know?",
            latency_ms=150
        )

        # Simulate Q&A flow...
        return {
            "message": "Inquiry handled",
            "extracted_data": {"action": "general_inquiry"}
        }


def simulate_multiple_calls():
    """Simulate multiple patient calls to generate telemetry data."""

    agent = DentalReceptionistAgent()

    # Simulate different scenarios
    scenarios = [
        ("555-0001", "successful booking"),
        ("555-0002", "cancellation"),
        ("555-0003", "failed booking - no availability"),
        ("555-0004", "abandoned call"),
        ("555-0005", "successful booking with issues"),
    ]

    for phone, scenario in scenarios:
        print(f"\n📞 Simulating call from {phone}: {scenario}")

        try:
            if scenario == "abandoned call":
                # Start but don't complete
                call_id = f"call_{uuid.uuid4().hex[:8]}"
                telemetry.start_call(call_id, workflow="appointment_booking")
                telemetry.track_turn(call_id, Role.AGENT, "Hello, how can I help you?")
                # Simulate abandonment
                telemetry.end_call(call_id, outcome=CallOutcome.ABANDONED)
            else:
                result = agent.handle_incoming_call(phone)
                print(f"✅ {result}")

        except Exception as e:
            print(f"❌ Call failed: {e}")

        # Small delay between calls
        time.sleep(1)

    # Flush all pending events
    telemetry.flush()
    print("\n📊 Telemetry data sent to Aviran dashboard")


def main():
    """Main entry point."""
    print("🦷 Dental Voice Agent with Aviran Telemetry")
    print("=" * 50)

    # Single call example
    agent = DentalReceptionistAgent()
    result = agent.handle_incoming_call("555-1234")
    print(f"\n✅ Call completed: {result}")

    # Multiple calls simulation
    print("\n" + "=" * 50)
    print("Simulating multiple calls...")
    simulate_multiple_calls()

    # Cleanup
    telemetry.close()
    print("\n✨ Done! Check your Aviran dashboard for real-time insights")


if __name__ == "__main__":
    main()