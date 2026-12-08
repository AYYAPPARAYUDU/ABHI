"""Secure Autonomous Tool Execution Engine (Phase A Hardened).

Coordinates native LLM function-calling cycles:
Model -> Structured Tool Call -> Supervisor & Security Authorization -> MCP Execution ->
Result Feedback -> Model Reasoning -> Final Response.
"""

import asyncio
from enum import Enum
import json
import logging
import re
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from backend.app.cognitive.supervisor.supervisor import central_supervisor
from backend.app.core.event_bus import ABHIEvent, EventCategory, event_bus
from backend.app.core.logging import logger
from backend.app.jarvis_modules.mcp_registry import mcp_registry
from backend.app.services.llm.ollama_client import LLMResponse, ToolCall, ollama_client


class ToolExecutionState(str, Enum):
    """Execution states representing the lifecycle of an autonomous tool call."""
    REQUESTED = "REQUESTED"
    VALIDATED = "VALIDATED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    AUTHORIZED = "AUTHORIZED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    DENIED = "DENIED"
    CANCELED = "CANCELED"
    TIMED_OUT = "TIMED_OUT"
    OUTCOME_UNCERTAIN = "OUTCOME_UNCERTAIN"
    VERIFIED = "VERIFIED"


class ToolExecutionRecord(BaseModel):
    """Audit record for an executed tool call."""
    call_id: str
    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    risk_tier: str = "Tier 1"
    state: ToolExecutionState = ToolExecutionState.REQUESTED
    is_idempotent: bool = True
    outcome_uncertain: bool = False
    authorized: bool = False
    authorization_reason: Optional[str] = None
    success: bool = False
    output: Optional[Any] = None
    error: Optional[str] = None
    execution_duration_ms: float = 0.0
    task_id: Optional[str] = None
    approval_id: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class ToolCycleResult(BaseModel):
    """Result of a complete multi-turn tool calling cycle."""
    final_response: str
    tool_records: List[ToolExecutionRecord] = Field(default_factory=list)
    rounds_executed: int = 0
    model: str = "abhi:latest"
    total_duration_ms: float = 0.0
    all_succeeded: bool = True


class SecureToolExecutor:
    """Security-governed multi-turn tool execution orchestrator."""

    def __init__(
        self,
        default_max_rounds: int = 4,
        default_per_tool_timeout: float = 10.0,
        max_total_calls_per_request: int = 8,
        default_overall_deadline: float = 60.0,
        max_tool_payload_chars: int = 20000,
    ):
        self.max_rounds = default_max_rounds
        self.per_tool_timeout = default_per_tool_timeout
        self.max_total_calls = max_total_calls_per_request
        self.overall_deadline = default_overall_deadline
        self.max_tool_payload_chars = max_tool_payload_chars

    def _sanitize_for_logging(self, data: Any) -> Any:
        """Redact sensitive patterns from tool logs."""
        if isinstance(data, dict):
            clean = {}
            for k, v in data.items():
                if any(s in k.lower() for s in ["password", "token", "secret", "key", "auth"]):
                    clean[k] = "[REDACTED]"
                else:
                    clean[k] = self._sanitize_for_logging(v)
            return clean
        elif isinstance(data, list):
            return [self._sanitize_for_logging(item) for item in data]
        return data

    def authorize_tool_call(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        consent_granted: bool = False,
        task_id: Optional[str] = None,
        approval_id: Optional[str] = None
    ) -> Tuple[bool, str, str, ToolExecutionState]:
        """Verify action against CentralSupervisor state and security risk tier.
        
        Returns: (is_authorized, risk_tier, reason, state)
        """
        # 1. Central Supervisor Emergency Lockout Gate
        if central_supervisor.is_emergency_locked:
            return False, "Tier 3", "Action blocked: CentralSupervisor is locked in EMERGENCY_STOP state.", ToolExecutionState.CANCELED

        # 2. Unknown tool rejection
        if tool_name not in mcp_registry.tools:
            return False, "Tier 3", f"Action blocked: Tool '{tool_name}' is not registered in system MCP registry.", ToolExecutionState.DENIED

        # 3. Risk Tier Assessment
        risk_tier = mcp_registry.get_tool_risk_tier(tool_name)

        if risk_tier == "Tier 1":
            # Safe read-only tools are automatically authorized
            return True, "Tier 1", "Authorized: Read-only safe operation.", ToolExecutionState.AUTHORIZED

        if risk_tier == "Tier 2":
            # Moderate actions (app launch, volume adjustment) authorized under supervision
            return True, "Tier 2", "Authorized: Standard supervised OS operation.", ToolExecutionState.AUTHORIZED

        if risk_tier == "Tier 3":
            # 1. Check if explicit CentralSupervisor approval token is supplied
            if approval_id and task_id:
                consumed, reason = central_supervisor.consume_approval(
                    approval_id=approval_id,
                    task_id=task_id,
                    tool_name=tool_name,
                    arguments=arguments
                )
                if consumed:
                    return True, "Tier 3", f"Authorized: CentralSupervisor approval token '{approval_id}' verified and consumed.", ToolExecutionState.AUTHORIZED
                else:
                    return False, "Tier 3", f"Action blocked: CentralSupervisor token verification failed: {reason}", ToolExecutionState.DENIED

            # 2. Legacy direct boolean consent (for safe test fixtures and direct supervisor overrides)
            if consent_granted:
                return True, "Tier 3", "Authorized: Operator consent verified directly.", ToolExecutionState.AUTHORIZED

            # 3. Otherwise, Tier 3 action requires explicit operator approval
            return False, "Tier 3", "Action blocked: Tier 3 critical operation requires explicit CentralSupervisor approval.", ToolExecutionState.AWAITING_APPROVAL

        return False, "Tier 3", "Action blocked: Unrecognized risk tier policy.", ToolExecutionState.DENIED

    async def execute_tool_call(
        self,
        call_id: str,
        tool_name: str,
        arguments: Dict[str, Any],
        consent_granted: bool = False,
        task_id: Optional[str] = None,
        approval_id: Optional[str] = None
    ) -> ToolExecutionRecord:
        """Authorize, validate, execute, and record a single tool invocation with strict state tracking."""
        start_ts = time.perf_counter()
        risk_tier = mcp_registry.get_tool_risk_tier(tool_name)
        is_idempotent = mcp_registry.is_tool_idempotent(tool_name)

        # 1. Authorization check
        authorized, tier, auth_reason, state = self.authorize_tool_call(
            tool_name=tool_name,
            arguments=arguments,
            consent_granted=consent_granted,
            task_id=task_id,
            approval_id=approval_id
        )

        effective_appr_id = approval_id

        # If blocked because approval is needed, create the CentralSupervisor approval request automatically if task_id exists
        if not authorized:
            duration_ms = (time.perf_counter() - start_ts) * 1000.0
            if state == ToolExecutionState.AWAITING_APPROVAL and task_id:
                try:
                    req = await central_supervisor.request_tool_approval(
                        task_id=task_id,
                        tool_name=tool_name,
                        arguments=arguments,
                        ttl_seconds=120.0,
                        reason="Tier 3 autonomous tool execution requested by model"
                    )
                    effective_appr_id = req.approval_id
                    auth_reason = f"Tier 3 approval required. Created CentralSupervisor request: {req.approval_id} (Expires in 120s)."
                except Exception as ex:
                    auth_reason = f"Failed to register approval request: {ex}"
                    state = ToolExecutionState.DENIED

            logger.warning(f"Tool '{tool_name}' [call_id={call_id}] {state.value}: {auth_reason}")
            return ToolExecutionRecord(
                call_id=call_id,
                tool_name=tool_name,
                arguments=self._sanitize_for_logging(arguments),
                risk_tier=tier,
                state=state,
                is_idempotent=is_idempotent,
                outcome_uncertain=False,
                authorized=False,
                authorization_reason=auth_reason,
                success=False,
                error=auth_reason,
                task_id=task_id,
                approval_id=effective_appr_id,
                execution_duration_ms=round(duration_ms, 2)
            )

        # 2. Argument validation
        valid, val_err = mcp_registry.validate_tool_call(tool_name, arguments)
        if not valid:
            duration_ms = (time.perf_counter() - start_ts) * 1000.0
            logger.warning(f"Tool '{tool_name}' argument validation failed: {val_err}")
            return ToolExecutionRecord(
                call_id=call_id,
                tool_name=tool_name,
                arguments=self._sanitize_for_logging(arguments),
                risk_tier=tier,
                state=ToolExecutionState.FAILED,
                is_idempotent=is_idempotent,
                outcome_uncertain=False,
                authorized=True,
                authorization_reason=auth_reason,
                success=False,
                error=val_err,
                task_id=task_id,
                approval_id=effective_appr_id,
                execution_duration_ms=round(duration_ms, 2)
            )

        # 3. Execution with timeout and uncertainty protection
        try:
            exec_res = await asyncio.wait_for(
                mcp_registry.invoke_tool(name=tool_name, args=arguments),
                timeout=self.per_tool_timeout
            )
            duration_ms = (time.perf_counter() - start_ts) * 1000.0
            success = bool(exec_res.get("success", False))
            output = exec_res.get("output")
            error = exec_res.get("error")

            exec_state = ToolExecutionState.COMPLETED if success else ToolExecutionState.FAILED

            return ToolExecutionRecord(
                call_id=call_id,
                tool_name=tool_name,
                arguments=self._sanitize_for_logging(arguments),
                risk_tier=tier,
                state=exec_state,
                is_idempotent=is_idempotent,
                outcome_uncertain=False,
                authorized=True,
                authorization_reason=auth_reason,
                success=success,
                output=output,
                error=error,
                task_id=task_id,
                approval_id=effective_appr_id,
                execution_duration_ms=round(duration_ms, 2)
            )
        except asyncio.TimeoutError:
            duration_ms = (time.perf_counter() - start_ts) * 1000.0
            if is_idempotent:
                # For read-only/idempotent tools, timeout is safe to report as TIMED_OUT and safe to retry
                timeout_msg = f"Tool execution timed out after {self.per_tool_timeout}s. Read-only operation safe to retry."
                exec_state = ToolExecutionState.TIMED_OUT
                uncertain = False
            else:
                # For state-mutating actions (app launch, volume, files), the action may have landed
                # before communication timed out. Outcome is UNCERTAIN and automatic retry is forbidden.
                timeout_msg = (
                    f"Tool execution timed out after {self.per_tool_timeout}s. "
                    "State mutation outcome is UNCERTAIN. Automatic retry is strictly prohibited to prevent duplicate side-effects."
                )
                exec_state = ToolExecutionState.OUTCOME_UNCERTAIN
                uncertain = True

            logger.error(f"Tool '{tool_name}' timed out: {timeout_msg}")
            return ToolExecutionRecord(
                call_id=call_id,
                tool_name=tool_name,
                arguments=self._sanitize_for_logging(arguments),
                risk_tier=tier,
                state=exec_state,
                is_idempotent=is_idempotent,
                outcome_uncertain=uncertain,
                authorized=True,
                authorization_reason=auth_reason,
                success=False,
                error=timeout_msg,
                task_id=task_id,
                approval_id=effective_appr_id,
                execution_duration_ms=round(duration_ms, 2)
            )
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_ts) * 1000.0
            logger.error(f"Tool '{tool_name}' crashed: {exc}")
            return ToolExecutionRecord(
                call_id=call_id,
                tool_name=tool_name,
                arguments=self._sanitize_for_logging(arguments),
                risk_tier=tier,
                state=ToolExecutionState.FAILED,
                is_idempotent=is_idempotent,
                outcome_uncertain=False,
                authorized=True,
                authorization_reason=auth_reason,
                success=False,
                error=str(exc),
                task_id=task_id,
                approval_id=effective_appr_id,
                execution_duration_ms=round(duration_ms, 2)
            )

    async def execute_cycle(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        allowed_tools: Optional[List[str]] = None,
        max_tier: int = 2,
        options: Optional[Dict[str, Any]] = None,
        consent_granted: bool = False,
        task_id: Optional[str] = None,
        approval_id: Optional[str] = None,
    ) -> ToolCycleResult:
        """Execute full multi-turn Model -> Tool -> Model execution cycle."""
        start_time = time.perf_counter()
        cycle_messages: List[Dict[str, Any]] = list(messages)
        tool_records: List[ToolExecutionRecord] = []
        executed_calls_signature: Set[str] = set()
        total_calls_count = 0

        # Retrieve Ollama tool schemas from MCPRegistry
        tools = mcp_registry.get_ollama_tool_definitions(
            allowed_tools=allowed_tools,
            max_tier=max_tier
        )

        rounds_executed = 0
        final_answer = ""
        target_model = model or "abhi:latest"

        for round_idx in range(1, self.max_rounds + 1):
            rounds_executed = round_idx
            elapsed_seconds = (time.perf_counter() - start_time)
            remaining_seconds = self.overall_deadline - elapsed_seconds
            if remaining_seconds <= 0:
                final_answer = "The tool execution cycle reached its overall deadline."
                break

            # 1. Invoke local neural model with current conversation and tool signatures
            try:
                resp: LLMResponse = await asyncio.wait_for(
                    ollama_client.chat(
                        messages=cycle_messages,
                        model=target_model,
                        tools=tools,
                        options=options
                    ),
                    timeout=max(0.1, remaining_seconds)
                )
            except asyncio.TimeoutError:
                final_answer = "The tool execution cycle reached its overall deadline."
                break

            # Check if model emitted tool calls
            if resp.has_tool_calls and resp.tool_calls:
                # Add assistant's message with tool_calls to conversation history
                asst_msg: Dict[str, Any] = {
                    "role": "assistant",
                    "content": resp.response or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in resp.tool_calls
                    ]
                }
                cycle_messages.append(asst_msg)

                # Process each tool call sequentially
                for tc in resp.tool_calls:
                    total_calls_count += 1
                    if total_calls_count > self.max_total_calls:
                        logger.warning("Tool call limit exceeded per request.")
                        cycle_messages.append({
                            "role": "tool",
                            "content": json.dumps({"error": "Max tool calls limit reached for this session."})
                        })
                        break

                    sig = f"{tc.function.name}:{json.dumps(tc.function.arguments, sort_keys=True)}"
                    if sig in executed_calls_signature:
                        logger.info(f"Duplicate tool call skipped: {sig}")
                        cycle_messages.append({
                            "role": "tool",
                            "content": json.dumps({"notice": "Tool previously executed with identical arguments."})
                        })
                        continue
                    executed_calls_signature.add(sig)

                    # Execute tool call
                    rec = await self.execute_tool_call(
                        call_id=tc.id or f"call_{uuid.uuid4().hex[:8]}",
                        tool_name=tc.function.name,
                        arguments=tc.function.arguments,
                        consent_granted=consent_granted,
                        task_id=task_id,
                        approval_id=approval_id
                    )
                    tool_records.append(rec)

                    # Prepare result payload for model feedback
                    if rec.success:
                        result_payload = {"status": "success", "result": rec.output}
                    else:
                        result_payload = {
                            "status": "failed",
                            "state": rec.state.value,
                            "outcome_uncertain": rec.outcome_uncertain,
                            "error": rec.error
                        }

                    # Append tool response
                    cycle_messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result_payload)[:self.max_tool_payload_chars]
                    })

                # Proceed to next round for model reasoning over tool output
                continue

            # Model did not emit tool calls -> it generated a final text response!
            final_answer = resp.response or ""
            break

        # If max rounds reached without a final text response, prompt model once to synthesize answer
        if not final_answer:
            summary_resp = await ollama_client.chat(
                messages=cycle_messages,
                model=target_model,
                tools=None,  # No tools allowed in final synthesis pass
                options=options
            )
            final_answer = summary_resp.response or "Tool execution completed successfully."

        total_dur_ms = (time.perf_counter() - start_time) * 1000.0
        all_ok = all(r.success for r in tool_records) if tool_records else True

        return ToolCycleResult(
            final_response=final_answer.strip(),
            tool_records=tool_records,
            rounds_executed=rounds_executed,
            model=target_model,
            total_duration_ms=round(total_dur_ms, 2),
            all_succeeded=all_ok
        )


secure_tool_executor = SecureToolExecutor()
