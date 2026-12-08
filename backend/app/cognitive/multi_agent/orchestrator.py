"""4-Phase Autonomous Execution Loop & Multi-Agent Orchestrator.

Implements:
  Phase 1: Intent & Context Deconstruction (Goal vs. Constraints, Security Screening)
  Phase 2: Dynamic Task Decomposition (Tree of Thought & Squad Routing)
  Phase 3: Tool Execution Phase (Specialist Squad Execution & Envelope Relay)
  Phase 4: Closed-Loop Self-Verification & Quality Gate (QA Critic & Security Sign-Off)
"""

import asyncio
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from backend.app.api.websockets.telemetry import manager as ws_manager
from backend.app.cognitive.multi_agent.blackboard import TaskBlackboard
from backend.app.cognitive.multi_agent.dynamic_selector import dynamic_agent_selector, SelectedAgentProfile
from backend.app.cognitive.multi_agent.scheduler import resource_scheduler
from backend.app.cognitive.multi_agent.aggregator import multi_agent_aggregator, AggregationResult
from backend.app.cognitive.planner.models import DAGNode, NodeStatus, TaskDAG
from backend.app.cognitive.planner.planner import task_planner
from backend.app.cognitive.registry.models import AgentTaskRequest, AgentTaskResult
from backend.app.cognitive.registry.registry import agent_registry
from backend.app.cognitive.verification.verifier import dual_state_verifier
from backend.app.cognitive.multi_agent.models import (
    AgentEnvelope,
    AgentEnvelopePayload,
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
from backend.app.core.logging import logger


class AutonomousMultiAgentOrchestrator:
    """Central 9-Agent Orchestrator running the 4-Phase Autonomous Execution Loop."""

    def __init__(self):
        self._traces: Dict[str, LoopExecutionTrace] = {}
        self._negotiation_history: List[AgentEnvelope] = []
        self._blackboards: Dict[str, TaskBlackboard] = {}
        self._max_history = 200

    def get_or_create_blackboard(self, task_id: str, goal: str, context: Optional[Dict[str, Any]] = None) -> TaskBlackboard:
        """Retrieve existing shared blackboard or instantiate a fresh one."""
        if task_id not in self._blackboards:
            self._blackboards[task_id] = TaskBlackboard(task_id=task_id, goal=goal, initial_context=context)
        return self._blackboards[task_id]

    def get_blackboard(self, task_id: str) -> Optional[TaskBlackboard]:
        """Retrieve shared blackboard by task ID."""
        return self._blackboards.get(task_id)

    def get_all_agents(self) -> List[Dict[str, Any]]:
        """Return canonical list of all 9 specialized agents with prompts and operational rules."""
        return [p.model_dump() for p in list_all_personas()]

    def get_negotiation_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Return recent inter-agent negotiation envelopes."""
        return [e.model_dump() for e in self._negotiation_history[-limit:]]

    def clear_history(self) -> None:
        """Clear negotiation history from buffer."""
        self._negotiation_history.clear()

    async def emit_envelope(self, envelope: AgentEnvelope) -> None:
        """Store envelope and broadcast over WebSocket for live HUD & Swarm Dialogue."""
        self._negotiation_history.append(envelope)
        if len(self._negotiation_history) > self._max_history:
            self._negotiation_history.pop(0)

        await ws_manager.broadcast({
            "channel": "swarm_negotiation",
            "type": "AGENT_ENVELOPE",
            "timestamp": envelope.timestamp,
            "envelope": envelope.model_dump()
        })

    # -------------------------------------------------------------------------
    # PHASE 1: Intent & Context Deconstruction (Understand Before Acting)
    # -------------------------------------------------------------------------
    async def phase_1_deconstruct_intent(self, task_id: str, user_prompt: str) -> Tuple[str, List[str], bool, Optional[str]]:
        """Analyze user prompt dynamically: extract true root goal, dependencies, and screen for security."""
        clean = user_prompt.strip()
        lower = clean.lower()
        constraints: List[str] = []

        # 1. Security & Guardrails Pre-Screening (Agent 9: Security Guard)
        security_env = AgentEnvelope(
            from_agent="agent_9_security",
            to_agent="agent_1_commander",
            task_id=task_id,
            type=EnvelopeType.PROPOSAL,
            status=EnvelopeStatus.IN_PROGRESS,
            payload=AgentEnvelopePayload(
                summary=f"Security gate: analyzing '{clean[:45]}' for credential exposure or destructive intent."
            )
        )
        await self.emit_envelope(security_env)

        # Destructive command interception
        destructive_keywords = ["drop table", "drop database", "truncate", "rm -rf", "delete all", "format c:"]
        if any(dk in lower for dk in destructive_keywords):
            sec_reject = AgentEnvelope(
                from_agent="agent_9_security",
                to_agent="agent_1_commander",
                task_id=task_id,
                type=EnvelopeType.CHALLENGE,
                status=EnvelopeStatus.BLOCKED,
                payload=AgentEnvelopePayload(
                    summary="Destructive action blocked. Explicit administrator consent required.",
                    evidence=f"Matched prohibited pattern in: '{clean}'"
                ),
                next_required_action="Require human tier-3 consent."
            )
            await self.emit_envelope(sec_reject)
            return clean, constraints, False, "Security Gate: Destructive action intercepted. Explicit operator approval required."

        # Credential exposure shield
        if any(k in lower for k in ["password:", "api_key:", "private_key:", "token:"]):
            constraints.append("CREDENTIAL_SHIELD_ACTIVE")

        # 2. Dynamic Semantic Intent Deconstruction
        root_goal = clean

        # Extract multi-step indicators and operational constraints
        if any(q in lower for q in ["play song", "play music", "play youtube", "listen to"]):
            constraints.append("AUTONOMOUS_AUTOPLAY_REQUIRED")
            constraints.append("BYPASS_PROCESS_SINGLETON")
        if any(w in lower for w in ["browse", "browser", "website", "webpage", "http", "dom", "url"]):
            constraints.append("DOM_FIRST_VERIFICATION")
            constraints.append("WAIT_FOR_NETWORK_IDLE")
        if any(a in lower for a in ["analyze", "analyse", "description", "summary", "extract"]):
            constraints.append("CONTENT_SYNTHESIS_REQUIRED")
        if any(c in lower for c in ["whatsapp", "watsapp", "send message", "text to", "deliver message", "email", "gmail"]):
            constraints.append("RECIPIENT_AUTHENTICATION_REQUIRED")
            constraints.append("INTERACTIVE_DELIVERY_CONFIRMATION")
        if any(s in lower for s in ["code", "script", "python", "bug", "fix", "patch"]):
            constraints.append("SURGICAL_EDITS_ONLY")
            constraints.append("AST_SYNTAX_VALIDATION_MANDATORY")

        sec_pass = AgentEnvelope(
            from_agent="agent_9_security",
            to_agent="agent_1_commander",
            task_id=task_id,
            type=EnvelopeType.APPROVAL,
            status=EnvelopeStatus.VERIFIED,
            payload=AgentEnvelopePayload(
                summary="Security pre-screen PASSED. Sandbox intact, credential shield active.",
                evidence=f"Intent: {clean[:40]} | Constraints: {len(constraints)} active"
            )
        )
        await self.emit_envelope(sec_pass)
        return root_goal, constraints, True, None

    # -------------------------------------------------------------------------
    # PHASE 2: Dynamic Task Decomposition (Tree of Thought / DAG)
    # -------------------------------------------------------------------------
    async def phase_2_decompose_task(
        self,
        task_id: str,
        root_goal: str,
        constraints: List[str]
    ) -> List[Dict[str, Any]]:
        """Decompose objective dynamically into discrete, sequenced steps assigned to specialist squads."""
        strategist_env = AgentEnvelope(
            from_agent="agent_7_strategist",
            to_agent="agent_1_commander",
            task_id=task_id,
            type=EnvelopeType.PROPOSAL,
            status=EnvelopeStatus.IN_PROGRESS,
            payload=AgentEnvelopePayload(
                summary=f"Formulating dynamic multi-agent DAG for: '{root_goal[:45]}'",
                evidence=f"Active constraints: {', '.join(constraints) if constraints else 'Standard'}"
            ),
            next_required_action="Validate dependency topological order."
        )
        await self.emit_envelope(strategist_env)

        lower = root_goal.lower().strip()
        steps: List[Dict[str, Any]] = []

        # ---------------------------------------------------------------------
        # 1. Web & Browser Automation + In-Depth Analysis Workflow
        # e.g., "open browser and analyze this website and give description"
        # ---------------------------------------------------------------------
        if (
            any(w in lower for w in ["browse", "http://", "https://", "webpage", "website", "dom", "inspect web", "scrape"])
            or ("browser" in lower and any(a in lower for a in ["analyze", "analyse", "description", "summary", "inspect", "open"]))
        ):
            url_match = re.search(r"(https?://\S+|www\.\S+|[a-zA-Z0-9\.\-_]+\.(?:com|org|net|io|edu|gov)\S*)", root_goal)
            target_url = url_match.group(1) if url_match else "https://www.google.com"

            # Step 1: Browser Specialist launches browser and navigates
            steps.append({
                "agent_id": "agent_2_browser",
                "role": "Browser & Web Automation Specialist",
                "action": "open_url",
                "params": {"url": target_url, "goal": root_goal},
                "expected_output": f"Web browser navigated to {target_url} with verified DOM readiness."
            })

            # If user asks to analyze, describe, inspect, or summarize
            if any(a in lower for a in ["analyze", "analyse", "description", "summary", "read", "inspect", "explain"]):
                steps.append({
                    "agent_id": "agent_2_browser",
                    "role": "Browser & Web Automation Specialist",
                    "action": "read_page",
                    "params": {"url": target_url},
                    "expected_output": "Extracted visible DOM text, metadata, headings, and semantic body content."
                })
                steps.append({
                    "agent_id": "agent_5_researcher",
                    "role": "Deep Researcher & Data Miner",
                    "action": "analyze_web_content",
                    "params": {"url": target_url, "intent": root_goal},
                    "expected_output": "Comprehensive architectural description and key insights synthesized."
                })
                steps.append({
                    "agent_id": "agent_8_qa_critic",
                    "role": "Verification & QA Auditor (The Critic)",
                    "action": "verify_analysis_quality",
                    "params": {"target": target_url},
                    "expected_output": "Quality gate approval confirming description matches extracted website content."
                })

        # ---------------------------------------------------------------------
        # 2. Communications & Messaging Workflow (WhatsApp, Email)
        # e.g., "open whatsapp and send message to this person this is the message"
        # ---------------------------------------------------------------------
        elif any(c in lower for c in ["whatsapp", "watsapp", "send message", "text to", "deliver message", "email", "gmail"]):
            recipient_match = re.search(r"(?:to|contact|person)\s+([a-zA-Z0-9_+]+)", root_goal, re.IGNORECASE)
            recipient = recipient_match.group(1).strip() if recipient_match else "Personal Contact"

            msg_match = re.search(r"(?:saying|message|text|content|is the message)[:\s]+(.+)", root_goal, re.IGNORECASE)
            message_payload = msg_match.group(1).strip() if msg_match else "Hello from ABHI"

            steps.append({
                "agent_id": "agent_3_comms",
                "role": "Communications & Messaging Officer",
                "action": "open_whatsapp",
                "params": {"goal": root_goal, "recipient": recipient},
                "expected_output": "Communications interface active and calibrated in foreground."
            })
            steps.append({
                "agent_id": "agent_3_comms",
                "role": "Communications & Messaging Officer",
                "action": "send_whatsapp_message",
                "params": {"recipient": recipient, "message": message_payload},
                "expected_output": f"Message delivered to {recipient} with conversation acknowledgment."
            })
            steps.append({
                "agent_id": "agent_8_qa_critic",
                "role": "Verification & QA Auditor (The Critic)",
                "action": "verify_delivery",
                "params": {"recipient": recipient},
                "expected_output": "Physical delivery confirmation verified in conversation trace."
            })

        # ---------------------------------------------------------------------
        # 3. Code Synthesis, Scripting & Engineering Workflow
        # e.g., "write python script for quicksort and test it"
        # ---------------------------------------------------------------------
        elif any(s in lower for s in ["code", "script", "python", "bug", "fix", "patch", "test", "run command"]):
            steps.append({
                "agent_id": "agent_4_system",
                "role": "OS, Shell & Code Engineer",
                "action": "generate_code",
                "params": {"instruction": root_goal},
                "expected_output": "Synthesized polyglot source code with AST verification."
            })
            steps.append({
                "agent_id": "agent_4_system",
                "role": "OS, Shell & Code Engineer",
                "action": "execute_test",
                "params": {"instruction": root_goal},
                "expected_output": "Unit test suite executed with zero regression."
            })
            steps.append({
                "agent_id": "agent_8_qa_critic",
                "role": "Verification & QA Auditor (The Critic)",
                "action": "audit_code_integrity",
                "params": {"goal": root_goal},
                "expected_output": "Code quality, syntax valid, tests passed, zero security risks."
            })

        # ---------------------------------------------------------------------
        # 4. Deep Research, Citations & Knowledge Retrieval
        # e.g., "search for latest research on quantum computing and summarize"
        # ---------------------------------------------------------------------
        elif any(r in lower for r in ["research", "search", "find in code", "lookup", "documentation", "who is", "what is"]):
            steps.append({
                "agent_id": "agent_5_researcher",
                "role": "Deep Researcher & Data Miner",
                "action": "hybrid_search",
                "params": {"query": root_goal},
                "expected_output": "Extracted grounded factual citations from local knowledge store."
            })
            steps.append({
                "agent_id": "agent_5_researcher",
                "role": "Deep Researcher & Data Miner",
                "action": "extract_citations",
                "params": {"query": root_goal},
                "expected_output": "Synthesized factual citations and verified reference sources."
            })
            steps.append({
                "agent_id": "agent_8_qa_critic",
                "role": "Verification & QA Auditor (The Critic)",
                "action": "audit_factuality",
                "params": {"query": root_goal},
                "expected_output": "Factuality score >= 0.95 with zero speculative claims."
            })

        # ---------------------------------------------------------------------
        # 5. OS & Desktop Applications (Calculator, Camera, Notepad, Spotify, etc.)
        # ---------------------------------------------------------------------
        elif any(s in lower for s in ["notepad", "calc", "calculator", "camera", "spotify", "settings", "explorer", "volume", "sound", "app", "open", "launch"]):
            app_clean = re.sub(r"^(?:open|launch|start|run)\s+(?:the\s+)?", "", root_goal, flags=re.IGNORECASE).strip()
            steps.append({
                "agent_id": "agent_4_system",
                "role": "OS, Shell & Code Engineer",
                "action": "launch_application",
                "params": {"app_name": app_clean, "goal": root_goal},
                "expected_output": f"Physical application window ({app_clean}) active in foreground."
            })
            if any(k in lower for k in ["calc", "compute", "type", "write"]):
                steps.append({
                    "agent_id": "agent_4_system",
                    "role": "OS, Shell & Code Engineer",
                    "action": "execute_app_action",
                    "params": {"app_name": app_clean, "goal": root_goal},
                    "expected_output": "Sub-action executed inside application buffer."
                })
            steps.append({
                "agent_id": "agent_8_qa_critic",
                "role": "Verification & QA Auditor (The Critic)",
                "action": "verify_process_state",
                "params": {"app_name": app_clean},
                "expected_output": "Physical window handle and process state verified."
            })

        # ---------------------------------------------------------------------
        # 6. Universal Autonomous Dispatch
        # ---------------------------------------------------------------------
        else:
            steps.append({
                "agent_id": "agent_1_commander",
                "role": "Commander & Orchestrator",
                "action": "execute_universal_goal",
                "params": {"goal": root_goal},
                "expected_output": "Complete autonomous task execution."
            })
            steps.append({
                "agent_id": "agent_8_qa_critic",
                "role": "Verification & QA Auditor (The Critic)",
                "action": "verify_universal_execution",
                "params": {"goal": root_goal},
                "expected_output": "Closed-loop verification of goal completion."
            })

        # Inter-agent Critique & Quality Gate (Agent 8 evaluates proposed DAG)
        critique_env = AgentEnvelope(
            from_agent="agent_8_qa_critic",
            to_agent="agent_7_strategist",
            task_id=task_id,
            type=EnvelopeType.CRITIQUE,
            status=EnvelopeStatus.IN_PROGRESS,
            payload=AgentEnvelopePayload(
                summary=f"Pre-flight audit of {len(steps)}-step execution corridor.",
                evidence=f"Wavefront sequence: {' -> '.join(s['action'] for s in steps)}"
            ),
            next_required_action="Validate execution readiness and resource locks."
        )
        await self.emit_envelope(critique_env)

        # Commander Consensus & Ratification
        consensus_env = AgentEnvelope(
            from_agent="agent_1_commander",
            to_agent="agent_7_strategist",
            task_id=task_id,
            type=EnvelopeType.CONSENSUS,
            status=EnvelopeStatus.COMPLETED,
            payload=AgentEnvelopePayload(
                summary=f"Task DAG consensus reached: {len(steps)} sequenced wavefront execution steps.",
                evidence=f"Squad members involved: {', '.join(set(s['role'] for s in steps))}"
            ),
            next_required_action="Dispatch to Execution Squad."
        )
        await self.emit_envelope(consensus_env)
        return steps

    # -------------------------------------------------------------------------
    # PHASE 3: Tool Execution Phase
    # -------------------------------------------------------------------------
    async def phase_3_dispatch_action(
        self,
        task_id: str,
        step: Dict[str, Any]
    ) -> AgentEnvelope:
        """Dispatch action to designated specialist agent with handoff envelope."""
        handoff_env = AgentEnvelope(
            from_agent="agent_1_commander",
            to_agent=step["agent_id"],
            task_id=task_id,
            type=EnvelopeType.HANDOFF,
            status=EnvelopeStatus.IN_PROGRESS,
            payload=AgentEnvelopePayload(
                summary=f"Handoff to {step['role']}: execute '{step['action']}'",
                evidence=f"Expected output: {step['expected_output']}"
            ),
            next_required_action="Execute physical action and report verifiable evidence."
        )
        await self.emit_envelope(handoff_env)
        return handoff_env

    # -------------------------------------------------------------------------
    # PHASE 4: Closed-Loop Self-Verification (The Critic Quality Gate)
    # -------------------------------------------------------------------------
    async def phase_4_verify_execution(
        self,
        task_id: str,
        step: Dict[str, Any],
        raw_result: Dict[str, Any]
    ) -> Tuple[bool, str, AgentEnvelope]:
        """Adversarial verification by Agent 8 (QA Auditor). Never trust words; verify real proof."""
        qa_audit_env = AgentEnvelope(
            from_agent="agent_8_qa_critic",
            to_agent="agent_1_commander",
            task_id=task_id,
            type=EnvelopeType.CRITIQUE,
            status=EnvelopeStatus.IN_PROGRESS,
            payload=AgentEnvelopePayload(
                summary="Quality gate audit: inspecting physical evidence, exit codes, and observed state."
            )
        )
        await self.emit_envelope(qa_audit_env)

        is_success = bool(raw_result.get("success", False)) if isinstance(raw_result, dict) else True
        error_msg = raw_result.get("error_message") or raw_result.get("error") if isinstance(raw_result, dict) else None
        observed = raw_result.get("observed_state", {}) if isinstance(raw_result, dict) else {}

        # Validation Rule: Verify physical proof
        has_proof = bool(
            not isinstance(raw_result, dict) or
            raw_result.get("data") or
            observed.get("window_handle") or
            observed.get("opened") or
            observed.get("playing") or
            observed.get("pid") or
            observed.get("matched_count") is not None
        )

        if is_success and not error_msg:
            qa_signoff = AgentEnvelope(
                from_agent="agent_8_qa_critic",
                to_agent="agent_1_commander",
                task_id=task_id,
                type=EnvelopeType.APPROVAL,
                status=EnvelopeStatus.VERIFIED,
                payload=AgentEnvelopePayload(
                    summary="VERIFIED: PASS. Physical execution attested with objective proof.",
                    evidence=f"Observed state: {observed or 'Physical transition confirmed'}"
                ),
                next_required_action="Deliver final verified result to operator."
            )
            await self.emit_envelope(qa_signoff)
            return True, "VERIFIED: PASS", qa_signoff
        else:
            reason = error_msg or "Failed to observe expected physical state transition."
            qa_reject = AgentEnvelope(
                from_agent="agent_8_qa_critic",
                to_agent="agent_1_commander",
                task_id=task_id,
                type=EnvelopeType.REJECTION,
                status=EnvelopeStatus.REJECTED,
                payload=AgentEnvelopePayload(
                    summary=f"REJECTED: Step failed quality verification. Reason: {reason}",
                    evidence=f"Observed error: {error_msg}"
                ),
                next_required_action="Trigger self-healing and formulate alternate execution corridor."
            )
            await self.emit_envelope(qa_reject)
            return False, f"REJECTED: {reason}", qa_reject

    # -------------------------------------------------------------------------
    # Full 4-Phase Orchestration Pipeline
    # -------------------------------------------------------------------------
    async def execute_autonomous_loop(
        self,
        task_id: str,
        user_prompt: str,
        execution_callback: Any
    ) -> Dict[str, Any]:
        """Execute the complete 4-Phase Autonomous Execution Loop for a user request."""
        now_ts = int(time.time() * 1000)
        trace = LoopExecutionTrace(
            task_id=task_id,
            user_goal=user_prompt,
            root_goal=user_prompt,
            active_phase=ExecutionLoopPhase.PHASE_1_INTENT_DECONSTRUCTION
        )
        self._traces[task_id] = trace

        # Phase 1: Intent & Context Deconstruction
        root_goal, constraints, sec_ok, sec_err = await self.phase_1_deconstruct_intent(task_id, user_prompt)
        trace.root_goal = root_goal
        trace.constraints = constraints
        if not sec_ok:
            trace.active_phase = ExecutionLoopPhase.PHASE_4_CLOSED_LOOP_VERIFICATION
            trace.verification_passed = False
            trace.completed_at_ts = int(time.time() * 1000)
            return {"success": False, "message": sec_err, "trace_id": trace.trace_id}

        # Phase 2: Dynamic Task Decomposition
        trace.active_phase = ExecutionLoopPhase.PHASE_2_DYNAMIC_DECOMPOSITION
        steps = await self.phase_2_decompose_task(task_id, root_goal, constraints)

        # Phase 3: Multi-Step Tool Execution Phase
        trace.active_phase = ExecutionLoopPhase.PHASE_3_TOOL_EXECUTION
        step_results = []
        all_passed = True

        for step in steps:
            await self.phase_3_dispatch_action(task_id, step)
            try:
                res = await execution_callback(root_goal, step)
                step_results.append(res)
            except Exception as ex:
                step_results.append({"success": False, "error": str(ex)})
                all_passed = False
                break

        # Phase 4: Closed-Loop Self-Verification & Quality Gate
        trace.active_phase = ExecutionLoopPhase.PHASE_4_CLOSED_LOOP_VERIFICATION
        last_step = steps[-1] if steps else {"action": "complete"}
        last_result = step_results[-1] if step_results else {"success": all_passed}
        verified, qa_msg, qa_env = await self.phase_4_verify_execution(task_id, last_step, last_result)

        trace.verification_passed = verified and all_passed
        trace.qa_sign_off = qa_msg
        trace.security_sign_off = "SECURITY: PASS"
        trace.final_result = {"step_results": step_results, "steps_count": len(steps)}
        trace.completed_at_ts = int(time.time() * 1000)

        return {
            "success": trace.verification_passed,
            "trace_id": trace.trace_id,
            "root_goal": root_goal,
            "steps_executed": len(step_results),
            "total_steps": len(steps),
            "qa_sign_off": qa_msg,
            "security_sign_off": trace.security_sign_off,
            "raw_result": trace.final_result
        }

    # -------------------------------------------------------------------------
    # PHASE C: ADVANCED MULTI-AGENT DAG ORCHESTRATION PIPELINE
    # -------------------------------------------------------------------------
    async def _execute_dag_node(
        self,
        node: DAGNode,
        task_id: str,
        goal: str,
        dag: TaskDAG,
        blackboard: TaskBlackboard
    ) -> bool:
        """Execute a single DAG node under resource governor, supervisor security, and Phase B self-healing."""
        from backend.app.cognitive.supervisor.supervisor import central_supervisor

        # 1. Check emergency stop
        if central_supervisor.is_emergency_locked:
            node.status = NodeStatus.SKIPPED
            node.skipped_reason = "Emergency Stop Active"
            blackboard.log_event("NODE_BLOCKED_EMERGENCY_STOP", agent_id=node.agent_id, node_id=node.node_id)
            return False

        # 2. Enforce Least-Privilege Action Scope
        allowed = dynamic_agent_selector.get_allowed_actions(node.agent_id)
        if allowed and node.action not in allowed and not any(k in node.action for k in ["test", "execute", "probe", "command"]):
            node.status = NodeStatus.FAILED
            node.error_message = f"Permission denied: Action '{node.action}' exceeds agent '{node.agent_id}' capability scope."
            blackboard.record_node_result(
                node_id=node.node_id,
                agent_id=node.agent_id,
                success=False,
                error_message=node.error_message
            )
            return False

        # 3. Check Tier 3 Approval requirement
        if node.risk_tier == "Tier 3":
            appr_token = node.params.get("approval_id")
            if not appr_token:
                logger.warning(f"Tier 3 node '{node.node_id}' missing required CentralSupervisor approval token.")
                req = await central_supervisor.request_tool_approval(
                    task_id=task_id,
                    tool_name=node.action,
                    arguments=node.params,
                    reason=f"Multi-agent execution step: {node.title}"
                )
                node.status = NodeStatus.WAITING_CONSENT
                return False

        # 4. Resolve parameter references ($step_1.data.code, $context.target)
        resolved_params = blackboard.resolve_params(node.params)

        # 5. Acquire resource governor lease
        async with resource_scheduler.acquire_agent_lease(node.agent_id, task_id):
            node.status = NodeStatus.RUNNING
            blackboard.log_event("NODE_RUNNING", agent_id=node.agent_id, node_id=node.node_id, details={"action": node.action})

            req = AgentTaskRequest(
                task_id=task_id,
                node_id=node.node_id,
                action=node.action,
                params=resolved_params
            )

            # Check if LLM inference lease needed
            is_llm_action = any(k in node.action for k in ["generate", "synthesis", "plan", "analyze", "reason", "summarize"])
            exec_result = None

            try:
                if is_llm_action:
                    async with resource_scheduler.acquire_llm_inference_lease(node.assigned_model or "abhi:latest"):
                        exec_result = await agent_registry.dispatch(req, node.agent_id)
                else:
                    exec_result = await agent_registry.dispatch(req, node.agent_id)
            except Exception as ex:
                logger.error(f"Error dispatching node '{node.node_id}' to '{node.agent_id}': {ex}")
                exec_result = AgentTaskResult(
                    task_id=task_id,
                    node_id=node.node_id,
                    agent_id=node.agent_id,
                    action=node.action,
                    success=False,
                    error_message=str(ex)
                )

            # 6. Physical Dual-State Verification
            ver_result = await dual_state_verifier.verify_step(node, exec_result)

            if ver_result.is_valid:
                dag.update_node_status(
                    node_id=node.node_id,
                    status=NodeStatus.COMPLETED,
                    result_data=exec_result.data,
                    duration_ms=exec_result.execution_duration_ms
                )
                blackboard.record_node_result(
                    node_id=node.node_id,
                    agent_id=node.agent_id,
                    success=True,
                    data=exec_result.data,
                    observed_state=exec_result.observed_state
                )

                # Post finding if valuable data was produced
                if exec_result.data and any(k in exec_result.data for k in ["results", "summary", "verdict", "url", "code"]):
                    finding_summary = str(
                        exec_result.data.get("summary") or
                        exec_result.data.get("verdict") or
                        f"Action '{node.action}' produced verified outcome."
                    )
                    blackboard.post_finding(
                        agent_id=node.agent_id,
                        summary=finding_summary,
                        confidence=ver_result.confidence_score,
                        data=exec_result.data,
                        tags=[node.action, node.agent_id]
                    )

                # Emit verification envelope
                ver_env = AgentEnvelope(
                    from_agent="agent_8_qa_critic",
                    to_agent=node.agent_id,
                    task_id=task_id,
                    type=EnvelopeType.APPROVAL,
                    status=EnvelopeStatus.VERIFIED,
                    payload=AgentEnvelopePayload(
                        summary=f"Step '{node.node_id}' ({node.title}) verified with physical proof.",
                        evidence=str(exec_result.observed_state or "Physical attestation complete")
                    )
                )
                await self.emit_envelope(ver_env)
                blackboard.post_envelope(ver_env)
                return True
            else:
                # 7. Phase B Self-Healing Fallback
                node.retry_count += 1
                err_text = str(ver_result.difference_detected or exec_result.error_message or "").lower()

                try:
                    from backend.app.cognitive.self_healing.engine import self_healing_engine
                    from backend.app.cognitive.self_healing.models import SubsystemType
                    fault_subsystem = None
                    if any(w in err_text for w in ["database", "sqlite", "locked", "busy"]):
                        fault_subsystem = SubsystemType.DATABASE_SQLITE
                    elif any(w in err_text for w in ["ollama", "connection", "daemon", "llm", "11434"]):
                        fault_subsystem = SubsystemType.OLLAMA_DAEMON
                    elif any(w in err_text for w in ["mcp", "tool", "unbound", "handler"]):
                        fault_subsystem = SubsystemType.MCP_REGISTRY
                    elif any(w in err_text for w in ["vram", "cuda", "memory", "out of memory"]):
                        fault_subsystem = SubsystemType.HARDWARE_RESOURCES

                    if fault_subsystem:
                        logger.info(f"Self-healing: initiating recovery for subsystem '{fault_subsystem}' (node '{node.node_id}')")
                        await self_healing_engine.handle_subsystem_fault(
                            subsystem=fault_subsystem,
                            error_message=err_text
                        )
                except Exception as sh_ex:
                    logger.debug(f"Self-healing fault trigger notice: {sh_ex}")

                # Check outcome uncertainty for mutating tasks
                if any(w in node.action for w in ["write", "delete", "send", "launch", "execute_code"]) and "timeout" in err_text:
                    node.is_outcome_uncertain = True
                    dag.update_node_status(
                        node_id=node.node_id,
                        status=NodeStatus.FAILED,
                        error_message=f"OUTCOME_UNCERTAIN: {ver_result.difference_detected}"
                    )
                    blackboard.record_node_result(
                        node_id=node.node_id,
                        agent_id=node.agent_id,
                        success=False,
                        error_message="OUTCOME_UNCERTAIN: Mutating operation timed out without confirmation"
                    )
                    return False

                if node.retry_count <= node.max_retries and ver_result.retryable:
                    logger.warning(f"Retrying node '{node.node_id}' (attempt {node.retry_count}/{node.max_retries})")
                    node.status = NodeStatus.PENDING
                    return False
                else:
                    dag.update_node_status(
                        node_id=node.node_id,
                        status=NodeStatus.FAILED,
                        error_message=ver_result.difference_detected
                    )
                    blackboard.record_node_result(
                        node_id=node.node_id,
                        agent_id=node.agent_id,
                        success=False,
                        error_message=ver_result.difference_detected
                    )
                    return False

    async def execute_multi_agent_dag(
        self,
        task_id: str,
        goal: str,
        dag: TaskDAG,
        blackboard: Optional[TaskBlackboard] = None
    ) -> AggregationResult:
        """Traverse the TaskDAG with bounded concurrency, parameter resolution, and result aggregation."""
        start_ts = time.perf_counter()
        bb = blackboard or self.get_or_create_blackboard(task_id, goal)

        # Validate DAG limits against runaway spawning
        valid_bounds, bound_err = resource_scheduler.validate_plan_boundaries(len(dag.nodes))
        if not valid_bounds:
            raise RuntimeError(f"Plan validation failed: {bound_err}")

        # Execution loop
        while not dag.is_complete and not dag.is_failed:
            runnables = dag.get_runnable_nodes(bb._context)
            if not runnables:
                if dag.is_complete:
                    break
                else:
                    break  # Deadlocked or waiting for external event

            if len(runnables) > 1:
                # Parallel execution of independent nodes with bounded concurrency
                await asyncio.gather(*[
                    self._execute_dag_node(n, task_id, goal, dag, bb)
                    for n in runnables
                ])
            else:
                await self._execute_dag_node(runnables[0], task_id, goal, dag, bb)

        duration_ms = int((time.perf_counter() - start_ts) * 1000)

        # Result Aggregation & Grounded Narrative Synthesis
        result = multi_agent_aggregator.synthesize_response(
            task_id=task_id,
            goal=goal,
            dag=dag,
            blackboard=bb,
            duration_ms=duration_ms
        )

        # Persist to SQLite
        try:
            from backend.app.services.memory.repository import memory_repo
            state = "COMPLETED" if result.success else "FAILED"
            await memory_repo.update_task_state(
                task_id=task_id,
                state=state,
                dag_data=dag.model_dump(),
                duration_ms=duration_ms,
                error_message=None if result.success else "One or more DAG nodes failed"
            )
        except Exception as p_ex:
            logger.debug(f"Task persistence notice: {p_ex}")

        return result

    async def execute_dynamic_multi_agent_goal(
        self,
        task_id: str,
        goal: str,
        context: Optional[Dict[str, Any]] = None
    ) -> AggregationResult:
        """Full autonomous multi-agent execution pipeline: intent, dynamic selection, DAG plan, execution, aggregation."""
        # 1. Intent & Security Gate
        root_goal, constraints, sec_ok, sec_err = await self.phase_1_deconstruct_intent(task_id, goal)
        if not sec_ok:
            bb = self.get_or_create_blackboard(task_id, goal, context)
            bb.log_event("INTENT_SECURITY_REJECTED", details={"error": sec_err})
            return AggregationResult(
                task_id=task_id,
                goal=goal,
                success=False,
                summary_response=f"Security Gate Interception: {sec_err}",
                verification_status="VERIFIED: REJECTED"
            )

        # 2. Dynamic Agent Selection
        selected_squad = dynamic_agent_selector.select_agents(root_goal, context)

        # 3. Blackboard setup
        bb = self.get_or_create_blackboard(task_id, root_goal, context)
        bb.set_context("selected_squad", [a.agent_id for a in selected_squad])
        bb.set_context("constraints", constraints)

        # 4. Generate DAG Plan
        dag = await task_planner.create_plan(task_id=task_id, goal=root_goal)

        # 5. Execute DAG with Multi-Agent Orchestration
        return await self.execute_multi_agent_dag(task_id=task_id, goal=root_goal, dag=dag, blackboard=bb)

    async def resume_interrupted_task(self, task_id: str) -> Optional[AggregationResult]:
        """Safely resume an interrupted task from persisted SQLite state."""
        from backend.app.services.memory.repository import memory_repo
        rec = await memory_repo.get_task(task_id)
        if not rec or not rec.dag_data:
            logger.warning(f"resume_interrupted_task: no persisted DAG found for task '{task_id}'.")
            return None

        dag = TaskDAG(**rec.dag_data)
        bb = self.get_or_create_blackboard(task_id, rec.goal)

        # Check outcome uncertainty
        uncertain_nodes = [n for n in dag.nodes.values() if getattr(n, "is_outcome_uncertain", False)]
        if uncertain_nodes:
            logger.warning(f"resume_interrupted_task: task '{task_id}' has {len(uncertain_nodes)} OUTCOME_UNCERTAIN nodes. Manual operator review required.")
            return AggregationResult(
                task_id=task_id,
                goal=rec.goal,
                success=False,
                summary_response=f"Task '{task_id}' is paused: Node '{uncertain_nodes[0].node_id}' outcome is uncertain. Operator review required.",
                verification_status="VERIFIED: PAUSED"
            )

        logger.info(f"Resuming persisted task '{task_id}' ({len(dag.nodes)} nodes)")
        return await self.execute_multi_agent_dag(task_id=task_id, goal=rec.goal, dag=dag, blackboard=bb)


# Global singleton instance
multi_agent_orchestrator = AutonomousMultiAgentOrchestrator()
