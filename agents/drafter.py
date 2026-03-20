"""
agents/drafter.py
─────────────────────────────────────────────────────────────────────────────
Generates structured RFP sections following Indian bank procurement format.

UPGRADES vs original:
  - Returns structured text with clearly delimited sections (parseable)
  - Instructs LLM to include measurable SLAs, penalty clauses, and
    compliance placeholders so the LawyerAgent has something to audit
  - Uses resilient LLM client (retry + fallback)
─────────────────────────────────────────────────────────────────────────────
"""

import logging
from langchain_core.messages import HumanMessage, SystemMessage
from core.llm_client import invoke_with_retry
from core.config import LLM_TEMPERATURE_DEFAULT

logger = logging.getLogger("rfp_system")

SYSTEM_PROMPT = """\
You are the Senior Technical Architect at Indian Bank's IT Strategy & Infrastructure Division.

Draft a professional RFP (Request for Proposal) section for the given requirement.

MANDATORY STRUCTURE — use these exact section headers:
## 1. Objective
## 2. Scope of Work
## 3. Technical Requirements
## 4. Security, Privacy & Data Localisation
## 5. SLA & Performance Metrics
## 6. Audit Rights & Compliance
## 7. Vendor Exit & Business Continuity
## 8. Sub-Contracting Restrictions
## 9. Reporting & Monitoring

RULES:
- Use formal Indian government procurement language.
- Section 5 must include at least one MEASURABLE SLA (e.g., 99.9% uptime).
- Section 6 must include a clause granting the Bank and RBI the right to audit.
- Section 7 must reference a transition/exit plan of minimum 90 days.
- Section 8 must restrict sub-contracting without prior written Bank approval.
- Do NOT include vendor names or pricing.
- Do NOT include legal citations — those are added by the Compliance team.
"""


class DrafterAgent:
    def generate_draft(self, requirement: str) -> str:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"Draft an RFP section for the following requirement:\n\n{requirement}"),
        ]
        result = invoke_with_retry(
            messages,
            temperature=LLM_TEMPERATURE_DEFAULT,
            agent_name="DrafterAgent",
            fallback_msg="Draft generation failed — please retry or escalate to procurement team.",
        )
        logger.info("DrafterAgent completed draft generation.")
        return result
