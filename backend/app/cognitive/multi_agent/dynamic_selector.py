"""Dynamic Specialist Agent Selection Engine.

Intelligently analyzes user goals and task context to select or instantiate
only the specific specialist agents required for execution, rather than
blindly invoking every agent or using static routing.
"""

import re
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field
from backend.app.cognitive.multi_agent.prompts import get_persona, list_all_personas
from backend.app.cognitive.registry.registry import agent_registry
from backend.app.core.logging import logger


class SelectedAgentProfile(BaseModel):
    """Specification of an agent selected to participate in a task plan."""
    agent_id: str
    name: str
    role: str
    squad: str
    capabilities: List[str]
    allowed_actions: List[str]
    risk_tier: str = "Tier 1"
    is_primary: bool = False
    is_verifier: bool = False
    rationale: str


class DynamicAgentSelector:
    """Selects the minimal, optimal agent squad matching a decomposed user goal."""

    def __init__(self):
        # Domain keyword to capability / agent mapping
        self._domain_mapping = {
            "research": ["rag_agent", "agent_5_researcher"],
            "browse": ["browser_agent", "agent_2_browser"],
            "comms": ["agent_3_comms"],
            "coding": ["coding_agent", "agent_4_system"],
            "system_ops": ["os_desktop_agent", "agent_4_system"],
            "testing": ["evaluation_agent", "agent_8_qa_critic"],
            "debugging": ["engineering_repair_agent"],
            "security": ["agent_9_security"],
            "verification": ["agent_8_qa_critic"],
            "planning": ["agent_7_strategist", "agent_1_commander"],
            "media": ["media_studio_agent"],
            "vision": ["perception_agent"],
            "business": ["business_agent"]
        }

    def analyze_domains(self, goal: str, context: Optional[Dict[str, Any]] = None) -> Set[str]:
        """Classify goal into functional domains."""
        g = goal.lower()
        domains = set()

        if any(w in g for w in ["search", "research", "find", "lookup", "documentation", "who is", "what is", "cite", "citation"]):
            domains.add("research")
        if any(w in g for w in ["browse", "website", "webpage", "http", "url", "scrape", "dom", "tab", "link"]):
            domains.add("browse")
        if any(w in g for w in ["whatsapp", "message", "sms", "alert", "email", "chat", "contact"]):
            domains.add("comms")
        if any(w in g for w in ["code", "script", "python", "function", "bug", "syntax", "git", "class", "module", "patch"]):
            domains.add("coding")
            domains.add("testing")
        if any(w in g for w in ["calc", "calculator", "notepad", "camera", "volume", "sound", "app", "window", "process", "cmd", "terminal", "restart", "shutdown", "power"]):
            domains.add("system_ops")
        if any(w in g for w in ["test", "benchmark", "evaluate", "verify", "audit", "qa", "check"]):
            domains.add("testing")
            domains.add("verification")
        if any(w in g for w in ["repair", "fix", "heal", "broken", "recover", "error", "exception"]):
            domains.add("debugging")
        if any(w in g for w in ["security", "auth", "credential", "permission", "safe", "threat", "token", "password"]):
            domains.add("security")
        if any(w in g for w in ["media", "video", "audio", "subtitle", "timeline", "youtube", "music", "song"]):
            domains.add("media")
        if any(w in g for w in ["screen", "ocr", "visual", "look at", "see", "grounding", "element"]):
            domains.add("vision")
        if any(w in g for w in ["invoice", "campaign", "affiliate", "treasury", "revenue", "price", "commerce"]):
            domains.add("business")

        # Default fallback domain if none matched
        if not domains:
            domains.add("system_ops")

        return domains

    def select_agents(
        self,
        goal: str,
        context: Optional[Dict[str, Any]] = None,
        require_verification: bool = True
    ) -> List[SelectedAgentProfile]:
        """Dynamically select required agents, assigning permissions and verification roles."""
        domains = self.analyze_domains(goal, context)
        selected_ids: Set[str] = set()
        profiles: List[SelectedAgentProfile] = []

        # 1. Select Domain Specialists
        for domain in domains:
            candidate_ids = self._domain_mapping.get(domain, [])
            for cid in candidate_ids:
                if cid not in selected_ids:
                    selected_ids.add(cid)
                    break  # Select primary specialist for this domain

        # 2. Always ensure Lead Architect / Commander is present if multi-agent
        if len(selected_ids) > 1 and "agent_1_commander" not in selected_ids:
            selected_ids.add("agent_1_commander")

        # 3. Always assign Independent Reviewer / QA Critic if verification is required
        if require_verification and "agent_8_qa_critic" not in selected_ids:
            selected_ids.add("agent_8_qa_critic")

        # 4. Include Security Guard if destructive or security-sensitive intent
        lower_g = goal.lower()
        if any(k in lower_g for k in ["delete", "remove", "drop", "auth", "token", "key", "password", "exec", "kill", "format"]):
            selected_ids.add("agent_9_security")

        # 5. Build rich profiles with scoped permissions from AgentRegistry and Personas
        from backend.app.cognitive.multi_agent.prompts import SPECIALIST_PERSONAS

        for aid in selected_ids:
            reg_agent = agent_registry.get_agent(aid)
            persona = SPECIALIST_PERSONAS.get(aid)

            capabilities = []
            allowed_actions = []
            role = "Specialist Agent"
            name = aid
            risk_tier = "Tier 1"
            squad = "EXECUTION"

            if reg_agent:
                name = reg_agent.metadata.name
                role = reg_agent.metadata.description
                capabilities = reg_agent.metadata.capabilities
                allowed_actions = list(reg_agent.metadata.capabilities)
                risk_tier = reg_agent.metadata.risk_tier
            elif persona:
                name = persona.name
                role = persona.role
                squad = persona.squad.value if hasattr(persona.squad, "value") else str(persona.squad)
                capabilities = persona.capabilities
                allowed_actions = list(persona.capabilities)
                risk_tier = persona.risk_tier

            is_verifier = aid in ["agent_8_qa_critic", "evaluation_agent"]
            is_primary = aid in ["agent_1_commander", "coding_agent", "os_desktop_agent", "browser_agent", "rag_agent"]

            profiles.append(
                SelectedAgentProfile(
                    agent_id=aid,
                    name=name,
                    role=role,
                    squad=squad,
                    capabilities=capabilities,
                    allowed_actions=allowed_actions,
                    risk_tier=risk_tier,
                    is_primary=is_primary,
                    is_verifier=is_verifier,
                    rationale=f"Selected for domain requirements: {', '.join(domains)}"
                )
            )

        logger.info(f"DynamicAgentSelector: selected {len(profiles)} agents for '{goal[:40]}': {[p.agent_id for p in profiles]}")
        return profiles

    def get_allowed_actions(self, agent_id: str) -> List[str]:
        """Return canonical allowed actions for an agent (enforcing least privilege)."""
        from backend.app.cognitive.multi_agent.prompts import SPECIALIST_PERSONAS

        reg_agent = agent_registry.get_agent(agent_id)
        if reg_agent:
            return reg_agent.metadata.capabilities

        if agent_id in SPECIALIST_PERSONAS:
            return SPECIALIST_PERSONAS[agent_id].capabilities

        alias_map = {
            "coding_agent": "agent_4_system",
            "browser_agent": "agent_2_browser",
            "rag_agent": "agent_5_researcher",
            "os_desktop_agent": "agent_4_system",
        }
        if agent_id in alias_map and alias_map[agent_id] in SPECIALIST_PERSONAS:
            return SPECIALIST_PERSONAS[alias_map[agent_id]].capabilities

        return []


# Global selector singleton
dynamic_agent_selector = DynamicAgentSelector()
