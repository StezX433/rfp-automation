"""
agents/orchestrator.py
─────────────────────────────────────────────────────────────────────────────
Routes incoming requests to the correct specialist agent.

FIX: Added validation so invalid/unexpected LLM output falls back to DRAFT
     instead of silently breaking the conditional edge routing.
─────────────────────────────────────────────────────────────────────────────
"""

import logging
from langchain_core.messages import HumanMessage, SystemMessage
from core.llm_client import invoke_with_retry
from core.config import LLM_MODEL

logger = logging.getLogger("rfp_system")

VALID_CATEGORIES = {"DRAFT", "QUERY", "COMPLIANCE", "CORRIGENDUM"}

SYSTEM_PROMPT = """\
You are a Request Router at Indian Bank's IT Procurement Division.

Classify the incoming request into EXACTLY ONE of these categories:

  DRAFT       — Creating or writing a new RFP section, clause, or document
  QUERY       — A vendor or officer asking a question about an existing RFP
  COMPLIANCE  — Checking, auditing, or validating a clause against RBI/CVC rules
  CORRIGENDUM — Amending, correcting, or updating an existing RFP clause

Rules:
- Respond with ONE WORD ONLY from the list above.
- Do not add punctuation, explanation, or any other text.
- If ambiguous, default to DRAFT.
"""


class Orchestrator:
    def __init__(self):
        self.model = LLM_MODEL

    def route_request(self, user_query: str) -> str:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_query),
        ]
        raw = invoke_with_retry(
            messages,
            temperature=0.0,
            agent_name="Orchestrator",
            fallback_msg="DRAFT",
        )
        # Normalise and validate
        category = raw.upper().strip().replace(".", "").split()[0] if raw.strip() else "DRAFT"
        if category not in VALID_CATEGORIES:
            logger.warning(
                f"Orchestrator returned unexpected category '{category}'. "
                f"Defaulting to DRAFT."
            )
            category = "DRAFT"
        logger.info(f"Orchestrator routed query to: {category}")
        return category
