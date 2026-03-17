from datetime import datetime
from enum import Enum
from typing import Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class AgentEnum(str, Enum):
    AUTO = "Auto"
    SME = "SME"
    DQ = "DQ"
    OPS = "OPS"


class AgentNameEnum(str, Enum):
    SME = "SME"
    DQ = "DQ"
    INC = "INC"
    SUPER_AGENT = "SuperAgent"


class OutputStageEnum(str, Enum):
    REASONING = "reasoning"
    PLANNING = "planning"
    EXECUTION = "execution"
    SUMMARY = "summary"


class FulfillmentStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETE = "complete"


class ActionStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class ActionType(str, Enum):
    TOOL_CALL = "tool_call"
    RESPONSE_GENERATION = "response_generation"


class UserQuery(BaseModel):
    session_id: UUID
    interaction_id: UUID
    user_query: str
    agent: AgentEnum
    # File itself will be handled via UploadFile at the endpoint layer
    file_upload: Optional[bytes] = None


class SuperAgentSelection(BaseModel):
    agent: AgentEnum
    reasoning: str


class AgentDocument(BaseModel):
    agent_endpoint: str
    agent_name: str
    agent_description: str


class AgentQuery(BaseModel):
    user_role: Literal["user", "admin", "developer"]
    session_id: UUID
    interaction_id: UUID
    # OpenAI-style messages: role in {"user", "assistant"}, content string
    current_chat_history: list[dict]


class ReasoningContent(BaseModel):
    reasoning_content: str


class ActionItem(BaseModel):
    action_id: UUID = Field(default_factory=uuid4)
    action_type: ActionType
    action_description: str
    tool_name: Optional[str] = None
    tool_args: Optional[dict] = None


class PlannedActions(BaseModel):
    planned_actions: list[ActionItem]


class ActionExecution(BaseModel):
    current_action_id: UUID
    action_reasoning: str
    action_status: ActionStatus
    action_output: Optional[str] = None


class SummaryOutput(BaseModel):
    summary: str


class ActivityEntry(BaseModel):
    type: Literal["llm_activity", "user_activity"]
    activity_id: UUID = Field(default_factory=uuid4)
    interaction_id: UUID
    # superAgentSelection | reasoningContent | plannedActions | actionExecution | SummaryOutput | userQuery
    activity_type: str
    agent_name: Optional[AgentNameEnum] = None
    body: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class RedisInteractionStatus(BaseModel):
    session_id: UUID
    interaction_id: UUID
    fulfillment_status: FulfillmentStatus
    activity_history: list[ActivityEntry]


class ConversationDocument(BaseModel):
    session_id: UUID
    user_id: UUID
    current_interaction_id: Optional[UUID] = None
    redis_key_for_current_interaction_id: Optional[str] = None
    conversation_history: list[ActivityEntry] = Field(default_factory=list)

