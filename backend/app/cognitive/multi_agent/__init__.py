"""Autonomous Multi-Agent Architecture Package for ABHI."""

from backend.app.cognitive.multi_agent.models import (
    AgentEnvelope,
    AgentEnvelopePayload,
    AgentPersona,
    EnvelopeStatus,
    EnvelopeType,
    ExecutionLoopPhase,
    LoopExecutionTrace,
    SquadType,
)
from backend.app.cognitive.multi_agent.prompts import (
    MASTER_AGENTIC_OPERATING_FRAMEWORK,
    get_persona,
    list_all_personas,
)
from backend.app.cognitive.multi_agent.orchestrator import (
    AutonomousMultiAgentOrchestrator,
    multi_agent_orchestrator,
)
from backend.app.cognitive.multi_agent.blackboard import (
    FindingRecord,
    JournalEntry,
    TaskBlackboard,
)
from backend.app.cognitive.multi_agent.dynamic_selector import (
    DynamicAgentSelector,
    SelectedAgentProfile,
    dynamic_agent_selector,
)
from backend.app.cognitive.multi_agent.scheduler import (
    MultiAgentResourceScheduler,
    resource_scheduler,
)
from backend.app.cognitive.multi_agent.aggregator import (
    AggregationResult,
    MultiAgentResultAggregator,
    multi_agent_aggregator,
)

__all__ = [
    "SquadType",
    "EnvelopeType",
    "EnvelopeStatus",
    "AgentEnvelopePayload",
    "AgentEnvelope",
    "AgentPersona",
    "ExecutionLoopPhase",
    "LoopExecutionTrace",
    "MASTER_AGENTIC_OPERATING_FRAMEWORK",
    "get_persona",
    "list_all_personas",
    "AutonomousMultiAgentOrchestrator",
    "multi_agent_orchestrator",
    "TaskBlackboard",
    "FindingRecord",
    "JournalEntry",
    "DynamicAgentSelector",
    "dynamic_agent_selector",
    "SelectedAgentProfile",
    "MultiAgentResourceScheduler",
    "resource_scheduler",
    "MultiAgentResultAggregator",
    "multi_agent_aggregator",
    "AggregationResult",
]

