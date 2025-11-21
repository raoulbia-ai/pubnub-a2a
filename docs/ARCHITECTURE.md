# Architecture Documentation

## System Overview

This document describes the architecture of the PubNub + A2A Protocol integration for enabling distributed GenAI agent communication.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Application Layer                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Calculator   │  │    Echo      │  │  Summarizer  │          │
│  │    Agent     │  │    Agent     │  │    Agent     │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
└─────────┼──────────────────┼──────────────────┼─────────────────┘
          │                  │                  │
┌─────────┼──────────────────┼──────────────────┼─────────────────┐
│         │         Bridge Layer (Integration)  │                 │
│         │                  │                  │                 │
│    ┌────▼──────────────────▼──────────────────▼────┐            │
│    │         A2A PubNub Bridge                     │            │
│    │  - Protocol Translation                       │            │
│    │  - Request/Response Correlation              │            │
│    │  - Message Routing                           │            │
│    └────┬──────────────────┬──────────────────┬────┘            │
└─────────┼──────────────────┼──────────────────┼─────────────────┘
          │                  │                  │
┌─────────┼──────────────────┼──────────────────┼─────────────────┐
│         │        Protocol & Messaging Layers  │                 │
│    ┌────▼────────┐    ┌────▼────────┐   ┌────▼────────┐        │
│    │ A2A Protocol│    │   Agent     │   │   PubNub    │        │
│    │   Module    │    │  Registry   │   │   Client    │        │
│    │             │    │             │   │             │        │
│    │ - JSON-RPC  │    │ - Discovery │   │ - Pub/Sub   │        │
│    │ - Messages  │    │ - Cards     │   │ - Presence  │        │
│    │ - Tasks     │    │ - Matching  │   │ - History   │        │
│    └─────────────┘    └─────────────┘   └──────┬──────┘        │
└──────────────────────────────────────────────────┼──────────────┘
                                                   │
                                          ┌────────▼────────┐
                                          │ PubNub Cloud    │
                                          │ Infrastructure  │
                                          └─────────────────┘
```

## Component Details

### 1. PubNub Client (`src/pubnub_client/`)

**Responsibilities:**
- Initialize and maintain PubNub connection
- Manage channel subscriptions
- Publish and receive messages
- Handle presence events

**Key Classes:**
- `PubNubClient` - Main client interface

**Configuration:**
- Publish/Subscribe keys
- UUID generation
- Channel naming conventions

### 2. A2A Protocol Module (`src/a2a_protocol/`)

**Responsibilities:**
- Format A2A-compliant messages
- Parse incoming A2A messages
- Validate JSON-RPC 2.0 structure
- Handle task lifecycle

**Key Classes:**
- `A2AMessage` - Base message class
- `A2ARequest` - Request message (method call)
- `A2AResponse` - Response message (result)
- `A2AError` - Error message (JSON-RPC error)

**Message Format:**
```json
{
  "jsonrpc": "2.0",
  "id": "unique-correlation-id",
  "method": "task.execute",
  "params": {
    "task_id": "task-uuid",
    "message": { ... }
  }
}
```

### 3. Agent Registry (`src/agent_registry/`)

**Responsibilities:**
- Maintain directory of available agents
- Match agent capabilities to task requirements
- Handle Agent Card publication and discovery
- Track agent presence

**Key Classes:**
- `AgentRegistry` - Central registry
- `AgentCard` - Agent capability descriptor

**Agent Card Schema:**
```json
{
  "name": "Agent Name",
  "version": "1.0.0",
  "capabilities": ["capability.1", "capability.2"],
  "description": "What this agent does",
  "endpoints": {
    "pubnub_channel": "agent-{id}"
  },
  "modalities": ["text", "audio", "video"]
}
```

### 4. Bridge Layer (`src/bridge/`)

**Responsibilities:**
- Translate between PubNub messages and A2A protocol
- Correlate requests with responses
- Route messages to appropriate handlers
- Manage temporary reply channels

**Key Classes:**
- `A2APubNubBridge` - Main integration coordinator

**Message Flow:**
1. Agent sends A2A request
2. Bridge wraps in PubNub message
3. Publishes to target agent's channel
4. Target agent processes via PubNub
5. Response routed through reply channel
6. Bridge unwraps and returns A2A response

### 5. Base Agent (`src/agents/`)

**Responsibilities:**
- Provide reusable agent framework
- Handle A2A protocol compliance
- Manage PubNub connectivity
- Implement common agent patterns

**Key Classes:**
- `BaseAgent` - Abstract base for all agents

**Agent Lifecycle:**
1. Initialize (connect to PubNub)
2. Register (publish Agent Card)
3. Listen (subscribe to inbox channel)
4. Process (handle incoming tasks)
5. Respond (send results back)
6. Cleanup (disconnect gracefully)

## Channel Architecture

### Channel Naming Convention

```
agent-registry          # Global agent discovery
agent-{agent-id}        # Agent-specific inbox
reply-{correlation-id}  # Temporary response channels
task-{task-id}          # Multi-party task collaboration
presence-{scope}        # Presence tracking
```

### Message Routing

**Discovery Flow:**
```
Client                  PubNub                  Agents
  |                       |                       |
  |-- Subscribe --------->|<----- Subscribe ------|
  |   (agent-registry)    |     (agent-registry)  |
  |                       |                       |
  |                       |<----- Publish --------|
  |<----- Receive --------|     (Agent Card)      |
  |   (Agent Cards)       |                       |
```

**Task Execution Flow:**
```
Client                  PubNub                  Agent
  |                       |                       |
  |-- Publish Task ------>|                       |
  |   (agent-{id})        |---> Deliver --------> |
  |                       |                       |
  |-- Subscribe --------->|                       |
  |   (reply-{corr-id})   |                       |
  |                       |                       |
  |                       |<----- Publish --------|
  |<----- Receive --------|    (reply-{corr-id})  |
  |   (Response)          |                       |
```

## Request/Response Correlation

### Challenge
PubNub is pub/sub (fire-and-forget), but A2A expects request/response.

### Solution
1. **Correlation IDs**: Each request gets unique UUID
2. **Reply Channels**: Temporary channels named `reply-{correlation-id}`
3. **Timeout Handling**: Requests timeout after configurable period
4. **Cleanup**: Reply channels unsubscribed after response received

### Implementation
```python
correlation_id = generate_uuid()
reply_channel = f"reply-{correlation_id}"

# Subscribe to reply channel
subscribe(reply_channel)

# Publish request with correlation ID
publish(agent_channel, {
    "jsonrpc": "2.0",
    "id": correlation_id,
    "method": "task.execute",
    "params": { ... }
})

# Wait for response with timeout
response = wait_for_message(reply_channel, timeout=30)

# Cleanup
unsubscribe(reply_channel)
```

## Security Considerations

### Current (POC)
- Using demo PubNub keys
- No authentication
- No message encryption
- No channel access control

### Future (Production)
- PubNub Access Manager for channel ACLs
- Token-based agent authentication
- Message-level encryption for sensitive data
- Rate limiting and abuse prevention
- Audit logging

## Scalability

### Current Design Supports:
- Hundreds of concurrent agents
- Thousands of messages per second
- Global distribution via PubNub network

### Scaling Strategies:
1. **Horizontal**: Add more agent instances
2. **Geographic**: Deploy agents in multiple regions
3. **Specialization**: Partition agents by capability
4. **Load Balancing**: Use capability-based routing

### Bottlenecks to Monitor:
- PubNub message rate limits
- Agent processing capacity
- Message size limits (PubNub: 32KB default)
- Registry lookup performance

## Error Handling

### Error Types:
1. **Connection Errors**: PubNub connectivity issues
2. **Protocol Errors**: Malformed A2A messages
3. **Agent Errors**: Agent-specific failures
4. **Timeout Errors**: No response within timeout period

### Error Strategy:
```python
try:
    response = send_task(agent, task)
except ConnectionError:
    # Retry with exponential backoff
    retry_with_backoff()
except ProtocolError:
    # Log and return error to client
    return A2AError(code=-32600, message="Invalid Request")
except TimeoutError:
    # Mark agent as potentially down
    registry.mark_suspect(agent)
    return A2AError(code=-32000, message="Timeout")
```

## Testing Strategy

### Unit Tests
- Individual component testing
- Mock PubNub connections
- Validate A2A message formatting

### Integration Tests
- Full message flow testing
- Agent discovery scenarios
- Request/response correlation

### End-to-End Tests
- Multi-agent scenarios
- Real PubNub connections (sandbox)
- Performance benchmarking

## Future Enhancements

### Phase 2
- [ ] Streaming support (SSE over PubNub)
- [ ] Multi-modal message support
- [ ] Enhanced error handling
- [ ] Security implementation

### Phase 3
- [ ] Persistent agent registry (database)
- [ ] Observability (metrics, tracing)
- [ ] Admin dashboard
- [ ] Production configuration

## References

- [PubNub Python SDK Docs](https://www.pubnub.com/docs/sdks/python)
- [A2A Protocol Specification](https://github.com/a2aproject/A2A)
- [JSON-RPC 2.0 Spec](https://www.jsonrpc.org/specification)
- [Six Thinking Hats Methodology](https://en.wikipedia.org/wiki/Six_Thinking_Hats)
