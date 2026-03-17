# SuperAgent ↔ Agent Contract

This document specifies how the SuperAgent sends requests to Agents and how Agents must respond by writing data to Redis. It is the definitive contract for Agent implementers.

---

## 1. How the SuperAgent Requests

### HTTP Invocation

The SuperAgent calls the Agent via **HTTP POST** to the Agent's `/SuperAgent` endpoint.

- **URL**: Stored in MongoDB `agents` collection as `agent_endpoint` (e.g. `https://agent-dq.example.com/SuperAgent` or `https://agent-dq.example.com` — SuperAgent appends `/SuperAgent` if missing)
- **Method**: `POST`
- **Headers**: `Content-Type: application/json`
- **Body**: JSON-serialized `AgentQuery` (see below)
- **Behavior**: Fire-and-forget. SuperAgent does not wait for the full response; it returns `202 Accepted` to the frontend with `interaction_id` and `session_id` immediately. The Agent processes asynchronously and writes incremental output to Redis.

### Request Payload: AgentQuery

```json
{
  "user_role": "user",
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "interaction_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
  "current_chat_history": [
    {"role": "user", "content": "<user_query>"},
    {"role": "assistant", "content": "planning - {interaction_id} - part 1 with no reasoning, but planned action todo list"},
    {"role": "assistant", "content": "action execution - {interaction_id} part 2 with no reasoning and action executed and action output"},
    {"role": "assistant", "content": "summary - {interaction_id} part 3 with final response to user"},
    {"role": "user", "content": "<new_user_query>"}
  ]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `user_role` | `"user"` \| `"admin"` \| `"developer"` | Role of the requesting user |
| `session_id` | UUID (string) | Chat session identifier (session_id ≡ chat ID) |
| `interaction_id` | UUID (string) | Unique identifier for this user request (interaction_id ≡ user request ID) |
| `current_chat_history` | array of `{role, content}` | OpenAI-style messages: only `role: "user"` or `role: "assistant"`, `content` string. No system message — each Agent manages its own system instructions. |

**Important:** The Agent must parse and update `current_chat_history` as it progresses. It reflects prior turns (user queries, planning, execution, summary) for context.

---

## 2. Where the Agent Must Store Data

All Agent output must be written to **Redis**. SuperAgent reads from Redis to serve the frontend (via `/poll/{interaction_id}`) and to persist completed conversations to MongoDB.

### Redis Key

| Item | Value |
|------|-------|
| **Key** | `ccaas_ai_agent_{interaction_id}_status` |
| **Example** | `ccaas_ai_agent_6ba7b810-9dad-11d1-80b4-00c04fd430c8_status` |
| **Note** | Use the `interaction_id` from the incoming `AgentQuery` |

### Redis Access

- **SuperAgent** creates the key and initial content (user_activity, optionally superAgentSelection) before calling the Agent.
- **Agent** must **append** new activities to `activity_history`. The Agent must **never delete** the Redis key — SuperAgent handles deletion when `fulfillment_status` becomes `"complete"`.
- **Redis connection**: The Agent uses the same Redis instance as SuperAgent (typically via shared Redis URL/config).

---

## 3. Redis Value Schema

The value at the key is a JSON object with this structure:

```json
{
  "session_id": "550e8400-e29b-41d4-a716-446655440000",
  "interaction_id": "6ba7b810-9dad-11d1-80b4-00c04fd430c8",
  "fulfillment_status": "in_progress",
  "activity_history": [
    {
      "type": "llm_activity",
      "activity_id": "uuid",
      "interaction_id": "uuid",
      "activity_type": "reasoningContent",
      "agent_name": "DQ",
      "body": { "reasoning_content": "..." },
      "timestamp": "2025-03-09T12:00:00.000Z"
    }
  ]
}
```

| Field | Type | Description |
|-------|------|-------------|
| `session_id` | string (UUID) | Same as in AgentQuery |
| `interaction_id` | string (UUID) | Same as in AgentQuery |
| `fulfillment_status` | `"in_progress"` \| `"complete"` | `"in_progress"` until the Agent has finished; then `"complete"` |
| `activity_history` | array | Append-only. Each element is an `ActivityEntry` (see below). |

---

## 4. How the Agent Should Send Data

The Agent sends data by **appending** new entries to `activity_history` in Redis. Each entry is an **ActivityEntry**.

### ActivityEntry Schema

```json
{
  "type": "llm_activity",
  "activity_id": "uuid",
  "interaction_id": "uuid",
  "activity_type": "reasoningContent",
  "agent_name": "DQ",
  "body": { ... },
  "timestamp": "2025-03-09T12:00:00.000Z"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `type` | `"llm_activity"` | Always `"llm_activity"` for Agent-generated activities |
| `activity_id` | string (UUID) | Unique ID for this activity |
| `interaction_id` | string (UUID) | Same as in AgentQuery |
| `activity_type` | string | One of: `reasoningContent`, `plannedActions`, `actionExecution`, `SummaryOutput` |
| `agent_name` | string | Agent name, e.g. `"DQ"`, `"SME"`, `"INC"` |
| `body` | object | Activity-specific payload (see below) |
| `timestamp` | string (ISO 8601) | When the activity was created |

### Activity Types and Body Schemas

#### 1. Reasoning (`activity_type: "reasoningContent"`)

Initial reasoning phase. No `interaction_id` generated yet at this stage in some flows; include it when available.

```json
{
  "type": "llm_activity",
  "activity_id": "<uuid>",
  "interaction_id": "<interaction_id>",
  "activity_type": "reasoningContent",
  "agent_name": "DQ",
  "body": {
    "reasoning_content": "I need to check the database for anomalies. I will use the anomaly detection tool..."
  },
  "timestamp": "<ISO8601>"
}
```

#### 2. Planning (`activity_type: "plannedActions"`)

Plan with a list of action items. An `interaction_id` is typically associated at this stage.

```json
{
  "type": "llm_activity",
  "activity_id": "<uuid>",
  "interaction_id": "<interaction_id>",
  "activity_type": "plannedActions",
  "agent_name": "DQ",
  "body": {
    "planned_actions": [
      {
        "action_id": "<uuid>",
        "action_type": "tool_call",
        "action_description": "Connect to database and run anomaly detection",
        "tool_name": "anomaly_detection",
        "tool_args": { "db": "people", "table": "users" }
      },
      {
        "action_id": "<uuid>",
        "action_type": "response_generation",
        "action_description": "Format results for user"
      }
    ]
  },
  "timestamp": "<ISO8601>"
}
```

**ActionItem fields:**
- `action_id`: UUID
- `action_type`: `"tool_call"` | `"response_generation"`
- `action_description`: string
- `tool_name`: string (optional, when `action_type` is `tool_call`)
- `tool_args`: object (optional, when `action_type` is `tool_call`)

#### 3. Execution (`activity_type: "actionExecution"`)

Per-step execution update. Emit one entry per step (or per status change).

```json
{
  "type": "llm_activity",
  "activity_id": "<uuid>",
  "interaction_id": "<interaction_id>",
  "activity_type": "actionExecution",
  "agent_name": "DQ",
  "body": {
    "current_action_id": "<uuid>",
    "action_reasoning": "Executing first step: connecting to database",
    "action_status": "in_progress",
    "action_output": null
  },
  "timestamp": "<ISO8601>"
}
```

Update with final result:

```json
{
  "body": {
    "current_action_id": "<uuid>",
    "action_reasoning": "Completed anomaly detection",
    "action_status": "completed",
    "action_output": "Found 3 anomalies: [...]"
  }
}
```

**action_status:** `"pending"` | `"in_progress"` | `"completed"` | `"failed"`

#### 4. Summary (`activity_type: "SummaryOutput"`)

Final response to the user. After this, set `fulfillment_status` to `"complete"`.

```json
{
  "type": "llm_activity",
  "activity_id": "<uuid>",
  "interaction_id": "<interaction_id>",
  "activity_type": "SummaryOutput",
  "agent_name": "DQ",
  "body": {
    "summary": "I have completed all steps. Based on the anomaly detection, here are the findings: ..."
  },
  "timestamp": "<ISO8601>"
}
```

---

## 5. Append Logic (How to Write to Redis)

The Agent must **append** to `activity_history` without overwriting existing entries. Recommended approach:

1. **GET** the current value at `ccaas_ai_agent_{interaction_id}_status`.
2. Parse the JSON.
3. Append the new `ActivityEntry` to `activity_history`.
4. **SET** the updated JSON back to the same key.

For concurrency safety, use Redis `WATCH` + transaction (or Lua script) so that concurrent appends do not lose updates.

**Important:** Do not create the key. SuperAgent creates it before calling the Agent. If the key is missing when the Agent starts, treat it as an error (SuperAgent should have created it).

---

## 6. Fulfillment Status

| Value | When to set |
|-------|--------------|
| `in_progress` | Default. Keep for all reasoning, planning, and execution steps. |
| `complete` | Set only after the final `SummaryOutput` activity has been appended. |

When `fulfillment_status` is set to `"complete"`:

1. SuperAgent will still return the full Redis payload to the frontend on the next `/poll` call.
2. SuperAgent will run a background task to: persist `activity_history` to MongoDB, clear `current_interaction_id` in the session, and delete the Redis key.
3. The Agent must not delete the key — SuperAgent owns that.

---

## 7. Typical Agent Flow

```
1. Receive POST /SuperAgent with AgentQuery
2. Parse session_id, interaction_id, current_chat_history
3. Redis key = ccaas_ai_agent_{interaction_id}_status (already exists)
4. Append reasoningContent activity → Redis
5. Append plannedActions activity → Redis
6. For each action:
   a. Append actionExecution (status: in_progress) → Redis
   b. Execute the action
   c. Append actionExecution (status: completed, with action_output) → Redis
7. Append SummaryOutput activity → Redis
8. Update fulfillment_status to "complete" in Redis
9. Return HTTP 200 (or 202) to SuperAgent (optional; SuperAgent does not block on this)
```

---

## 8. Summary Table

| Responsibility | SuperAgent | Agent |
|----------------|------------|-------|
| Create Redis key | Yes (before calling Agent) | No |
| Append to activity_history | Yes (user_activity, superAgentSelection) | Yes (reasoningContent, plannedActions, actionExecution, SummaryOutput) |
| Set fulfillment_status | Yes (init: in_progress) | Yes (final: complete) |
| Delete Redis key | Yes (when complete) | Never |
| Read from Redis | Yes (for /poll) | No |
| Persist to MongoDB | Yes (on completion) | No |
