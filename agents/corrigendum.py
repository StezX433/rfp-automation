"""
agents/corrigendum.py
─────────────────────────────────────────────────────────────────────────────
Corrigendum / Amendment Generation Agent.

FIX: Was instantiated but never used in original workflow.
     Now generates formal corrigendum notices AND records version history
     via AuditLogger.log_corrigendum().

UPGRADE: Structured output with corrigendum metadata + change table.
─────────────────────────────────────────────────────────────────────────────
"""

import logging
from langchain_core.messages import HumanMessage, SystemMessage
from core.llm_client import invoke_with_retry
from core.config import LLM_TEMPERATURE_DEFAULT

logger = logging.getLogger("rfp_system")

SYSTEM_PROMPT = """\
You are a Senior Procurement Specialist at Indian Bank responsible for issuing formal Corrigenda.

A Corrigendum is an official amendment to a published RFP. It must follow CVC procurement norms.

MANDATORY OUTPUT FORMAT — use this exact structure:

---
CORRIGENDUM NOTICE
Indian Bank — Procurement Department

Corrigendum Reference No: [CORR-{VERSION}-{YEAR}]
Date of Issue: [Today's date]
Original RFP Reference: [To be filled by procurement team]

AMENDMENT DETAILS:

| Page No | Clause No | Existing Clause | Revised Clause | Reason for Change |
|---------|-----------|-----------------|----------------|-------------------|
| [fill]  | [fill]    | [original text] | [revised text] | [brief reason]    |

IMPORTANT NOTES:
1. This corrigendum supersedes the original clause(s) listed above.
2. All other terms and conditions of the original RFP remain unchanged.
3. Vendors must acknowledge receipt of this corrigendum in their bid submission.
4. Last date for bid submission remains [UNCHANGED/EXTENDED TO: specify if extended].

For queries regarding this corrigendum, contact:
Procurement Cell, Indian Bank | procurement@indianbank.in
---

Rules:
- Use formal government procurement language.
- The table must have ALL five columns filled.
- Never invent page or clause numbers — use placeholder if unknown.
- If the change affects submission deadlines, flag it explicitly.
"""


class CorrigendumAgent:
    def create_amendment(
        self,
        original_clause: str,
        update_requirement: str,
        rfp_title: str = "RFP Document",
        version_no: int = 1,
    ) -> str:
        """
        Generates a formal corrigendum notice.
        version_no should come from AuditLogger.log_corrigendum().
        """
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=(
                f"RFP TITLE: {rfp_title}\n"
                f"CORRIGENDUM VERSION: {version_no}\n\n"
                f"ORIGINAL CLAUSE:\n{original_clause}\n\n"
                f"REQUIRED CHANGE / REASON:\n{update_requirement}"
            )),
        ]

        result = invoke_with_retry(
            messages,
            temperature=LLM_TEMPERATURE_DEFAULT,
            agent_name="CorrigendumAgent",
            fallback_msg="Corrigendum generation failed — draft manually per CVC format.",
        )

        logger.info(f"CorrigendumAgent generated v{version_no} for '{rfp_title}'")
        return result
