# Aviran Telemetry SDK for Python

Monitor any AI agent from any vendor with Aviran's vendor-agnostic telemetry platform.

## Features

- Vendor agnostic. Works with OpenAI, Anthropic, Vapi, Bland, or any custom agent.
- Real-time monitoring of calls, turns, errors, and tool usage.
- Issue detection for missing fields, policy violations, and drift.
- Cost tracking for token usage and costs across all agents.
- Simple integration with decorators and context managers.
- Batching support for high-volume agents.

## Installation

```bash
pip install aviran-telemetry
```

## Quick Start

### Basic Usage

```python
from aviran_telemetry import TelemetryClient, Role, EventType, CallOutcome

# Initialize the client
client = TelemetryClient(
    api_key="avr_your_api_key_here",
    organization_id="your_org_id",
    agent_id="dental_agent_v1"
)

# Start a call
call = client.start_call(
    call_id="call_123",
    workflow="appointment_booking"
)

# Track conversation turns
client.track_turn(
    call_id="call_123",
    role=Role.USER,
    text="I'd like to book an appointment for next Tuesday"
)

client.track_turn(
    call_id="call_123",
    role=Role.AGENT,
    text="I can help you with that. What time works best for you?",
    latency_ms=450,
    token_count=15,
    cost_usd=0.0003
)

# Track tool usage
client.track_tool_call(
    call_id="call_123",
    tool_name="calendar_api",
    tool_args={"date": "2025-11-24", "time": "14:00"},
    tool_result={"available": True, "slot_id": "slot_456"},
    latency_ms=120
)

# End the call
client.end_call(
    call_id="call_123",
    outcome=CallOutcome.SUCCESS,
    extracted_data={
        "appointment_date": "2025-11-24",
        "appointment_time": "14:00",
        "patient_name": "John Doe",
        "patient_phone": "555-0123"
    }
)
```

### Using Decorators

```python
from aviran_telemetry import set_client, track_call, track_turn, track_tool
from aviran_telemetry import TelemetryClient, Role

# Set global client
client = TelemetryClient(api_key="avr_your_key", organization_id="org_123")
set_client(client)

# Automatically track entire calls
@track_call(workflow="appointment_booking")
def handle_appointment_request(patient_id, requested_date):
    # Your appointment logic here
    return {"appointment_id": "apt_789", "confirmed": True}

# Track individual conversation turns
@track_turn(role=Role.AGENT)
def generate_response(call_id, user_input):
    response = llm.generate(user_input)  # Your LLM call
    return response

# Track tool/function calls
@track_tool("calendar_check")
def check_availability(call_id, date, time):
    # Check calendar availability
    return {"available": True}
```

## Integration Examples

### OpenAI Integration

```python
import openai
from aviran_telemetry import TelemetryClient, Role

client = TelemetryClient(api_key="avr_key", organization_id="org_id")

def chat_with_openai(call_id, user_message):
    # Track user turn
    client.track_turn(call_id, Role.USER, user_message)

    # Call OpenAI
    start = time.time()
    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[{"role": "user", "content": user_message}]
    )
    latency_ms = (time.time() - start) * 1000

    # Extract response details
    agent_message = response.choices[0].message.content
    tokens = response.usage.total_tokens
    cost = tokens * 0.00002  # Example pricing

    # Track agent turn
    client.track_turn(
        call_id=call_id,
        role=Role.AGENT,
        text=agent_message,
        latency_ms=latency_ms,
        token_count=tokens,
        cost_usd=cost
    )

    return agent_message
```

### Anthropic Claude Integration

```python
import anthropic
from aviran_telemetry import TelemetryClient, Role

client = TelemetryClient(api_key="avr_key", organization_id="org_id")
claude = anthropic.Anthropic()

def chat_with_claude(call_id, user_message):
    # Track user turn
    client.track_turn(call_id, Role.USER, user_message)

    # Call Claude
    start = time.time()
    response = claude.messages.create(
        model="claude-3-opus-20240229",
        messages=[{"role": "user", "content": user_message}]
    )
    latency_ms = (time.time() - start) * 1000

    # Track agent turn
    client.track_turn(
        call_id=call_id,
        role=Role.AGENT,
        text=response.content,
        latency_ms=latency_ms,
        metadata={"model": "claude-3-opus"}
    )

    return response.content
```

### Vapi Voice Agent Integration

```python
from flask import Flask, request
from aviran_telemetry import TelemetryClient, Role, EventType

app = Flask(__name__)
client = TelemetryClient(api_key="avr_key", organization_id="dental_clinic")

@app.route('/vapi-webhook', methods=['POST'])
def vapi_webhook():
    data = request.json
    event_type = data.get('type')

    if event_type == 'call-started':
        client.start_call(
            call_id=data['call']['id'],
            workflow="appointment_booking",
            metadata={"channel": "phone", "language": "en-US"}
        )

    elif event_type == 'speech-update':
        # Track conversation turns
        client.track_turn(
            call_id=data['call']['id'],
            role=Role.USER if data['role'] == 'user' else Role.AGENT,
            text=data['transcript'],
            latency_ms=data.get('latency')
        )

    elif event_type == 'function-call':
        # Track tool usage
        client.track_tool_call(
            call_id=data['call']['id'],
            tool_name=data['function']['name'],
            tool_args=data['function']['arguments'],
            tool_result=data['function']['result']
        )

    elif event_type == 'call-ended':
        client.end_call(
            call_id=data['call']['id'],
            outcome=CallOutcome.SUCCESS if data['status'] == 'completed' else CallOutcome.FAILED,
            metadata={"duration": data['duration'], "cost": data['cost']}
        )

    return {'status': 'ok'}
```

## Advanced Features

### Batch Processing

For high-volume agents, use batching to reduce API calls:

```python
client = TelemetryClient(
    api_key="avr_key",
    batch_size=100,        # Send events in batches of 100
    flush_interval=5.0,    # Auto-flush every 5 seconds
    async_mode=True        # Non-blocking event sending
)

# Events are automatically batched and sent efficiently
for i in range(1000):
    client.track_turn(f"call_{i}", Role.AGENT, f"Response {i}")

# Force flush when needed
client.flush()
```

### Error Handling

```python
from aviran_telemetry import track_error

@track_error(error_code="CALENDAR_API_ERROR")
def check_calendar(call_id, date):
    # This will automatically track any errors that occur
    result = external_calendar_api.check(date)
    return result

# Or manually track errors
try:
    risky_operation()
except Exception as e:
    client.track_error(
        call_id="call_123",
        error_code="OPERATION_FAILED",
        error_message=str(e),
        metadata={"traceback": traceback.format_exc()}
    )
```

### Context Manager

```python
from aviran_telemetry import TelemetryClient

# Automatic cleanup with context manager
with TelemetryClient(api_key="avr_key") as client:
    client.start_call("call_123")
    # ... your agent logic ...
    client.end_call("call_123")
# Events are flushed automatically when exiting
```

## API Reference

### TelemetryClient

Main client for sending telemetry events.

```python
TelemetryClient(
    api_key: str,                          # Your Aviran API key
    api_url: str = "https://api.aviran.io", # API endpoint
    organization_id: Optional[str] = None,  # Your organization ID
    agent_id: Optional[str] = None,         # Default agent ID
    batch_size: int = 100,                  # Batch size for events
    flush_interval: float = 5.0,            # Auto-flush interval
    async_mode: bool = True,                # Async event sending
    debug: bool = False                     # Debug logging
)
```

### Key Methods

- `start_call(call_id, workflow, session_id, metadata)` - Start tracking a call
- `end_call(call_id, outcome, extracted_data, metadata)` - End a call
- `track_turn(call_id, role, text, latency_ms, token_count, cost_usd)` - Track conversation turn
- `track_error(call_id, error_code, error_message, metadata)` - Track an error
- `track_tool_call(call_id, tool_name, tool_args, tool_result, latency_ms)` - Track tool usage
- `flush()` - Force flush pending events
- `close()` - Close client and cleanup

### Event Types

- `CALL_STARTED` - Call initiated
- `TURN` - Conversation turn (user/agent speech)
- `CALL_ENDED` - Call completed
- `ERROR` - Error occurred
- `TOOL_CALLED` - Tool/function invoked
- `METRIC` - Custom metric
- `WORKFLOW_TRANSITION` - Workflow state change

### Roles

- `AGENT` - AI agent
- `USER` / `PATIENT` - End user
- `STAFF` - Human agent
- `SYSTEM` - System message

### Call Outcomes

- `SUCCESS` - Completed successfully
- `FAILED` - Failed with error
- `PARTIAL` - Partially completed
- `ABANDONED` - User abandoned
- `TRANSFERRED` - Transferred to human

## Best Practices

1. Always use call_id. Ensure every event is associated with a call_id.
2. Track costs. Include token_count and cost_usd for accurate billing.
3. Extract structured data. Use extracted_data to capture key information.
4. Set appropriate workflows. This helps with filtering and analysis.
5. Handle errors gracefully. Always track errors for debugging.
6. Batch for performance. Use batching for high-volume scenarios.
7. Include metadata. Add relevant context in metadata fields.

## Environment Variables

You can also configure the SDK using environment variables:

```bash
export AVIRAN_API_KEY="avr_your_key_here"
export AVIRAN_ORG_ID="your_org_id"
export AVIRAN_AGENT_ID="agent_id"
export AVIRAN_API_URL="https://api.aviran.io"
```

## Support

- Documentation: https://docs.aviran.io
- Issues: https://github.com/aviran/aviran-telemetry-python/issues
- Email: support@aviran.io

## License

MIT License - See LICENSE file for details