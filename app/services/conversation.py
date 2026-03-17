"""Build chat history as user/assistant only (no system) for the Agent."""
from app.models.schemas import ActivityEntry

# Activity types we expose in chat history (planning, execution, summary)
PLANNING = "plannedActions"
EXECUTION = "actionExecution"
SUMMARY = "SummaryOutput"
USER_QUERY = "userQuery"


def build_chat_history(
    conversation_history: list[ActivityEntry],
    current_user_content: str,
    file_context: str | None = None,
) -> list[dict]:
    """
    Build OpenAI-style messages: only role "user" and "assistant".
    - user_activity with userQuery -> {"role": "user", "content": "..."}
    - llm_activity plannedActions -> {"role": "assistant", "content": "planning - {id} - ..."}
    - llm_activity actionExecution -> {"role": "assistant", "content": "action execution - {id} ..."}
    - llm_activity SummaryOutput -> {"role": "assistant", "content": "summary - {id} ..."}
    Exclude reasoningContent and superAgentSelection.
    """
    messages: list[dict] = []
    for entry in conversation_history:
        if entry.type == "user_activity" and entry.activity_type == USER_QUERY:
            body = entry.body or {}
            content = body.get("user_query") or body.get("content") or ""
            if content:
                messages.append({"role": "user", "content": content})
        elif entry.type == "llm_activity":
            if entry.activity_type == PLANNING:
                content = _format_planning(entry)
                if content:
                    messages.append({"role": "assistant", "content": content})
            elif entry.activity_type == EXECUTION:
                content = _format_execution(entry)
                if content:
                    messages.append({"role": "assistant", "content": content})
            elif entry.activity_type == SUMMARY:
                content = _format_summary(entry)
                if content:
                    messages.append({"role": "assistant", "content": content})
    # Append current user message (and optional file context)
    user_content = current_user_content
    if file_context:
        user_content = f"{file_context}\n\n---\nUser query: {current_user_content}"
    messages.append({"role": "user", "content": user_content})
    return messages


def _format_planning(entry: ActivityEntry) -> str:
    body = entry.body or {}
    interaction_id = entry.interaction_id
    planned = body.get("planned_actions", [])
    parts = [f"planning - {interaction_id} - part 1 with no reasoning, but planned action todo list"]
    if planned:
        for i, a in enumerate(planned):
            desc = a.get("action_description", "") if isinstance(a, dict) else getattr(a, "action_description", "")
            parts.append(f"  {i+1}. {desc}")
    return "\n".join(parts)


def _format_execution(entry: ActivityEntry) -> str:
    body = entry.body or {}
    interaction_id = entry.interaction_id
    action_id = body.get("current_action_id", "")
    status = body.get("action_status", "")
    output = body.get("action_output", "")
    return f"action execution - {interaction_id} part 2 with no reasoning and action executed and action output (action_id={action_id}, status={status}): {output}"


def _format_summary(entry: ActivityEntry) -> str:
    body = entry.body or {}
    interaction_id = entry.interaction_id
    summary = body.get("summary", "")
    return f"summary - {interaction_id} part 3 with final response to user: {summary}"
