"""
agents/analyst.py
─────────────────────────────────────────────────────────────────────────────
Chief Quality Officer / Final Review Agent.

FIX: Original hardcoded approval=False. This version:
  - Parses LLM YES/NO recommendation from response text
  - Returns structured review with explicit approval_recommendation flag
  - Provides reasoning for its recommendation
─────────────────────────────────────────────────────────────────────────────
"""

import re
import logging
from langchain_core.messages import HumanMessage, SystemMessage
from core.llm_client import invoke_with_retry
from core.config import LLM_TEMPERATURE_DEFAULT

logger = logging.getLogger("rfp_system")

SYSTEM_PROMPT = """\
You are the Chief Quality Officer at Indian Bank. You review finalized RFP sections
before they are submitted for DGM/GM sign-off and publication.

You receive:
1. The technical draft (written by the Drafting team)
2. The compliance audit report (produced by the Legal & Compliance team)

Your responsibilities:
- Synthesize both inputs into an executive summary for senior management.
- Provide a final quality verdict with clear reasoning.
- Flag any HIGH-RISK items that require DGM-level attention before approval.

MANDATORY OUTPUT FORMAT:

### EXECUTIVE REVIEW REPORT

**1. Requirement Overview:**
[2-3 sentences summarising what the RFP section covers]

**2. Technical Specifications Assessment:**
[Assessment of completeness and quality of technical requirements]

**3. Regulatory Compliance Status:**
[Summary of compliance audit findings — CRITICAL issues must be highlighted]

**4. Risk Register:**
| Risk | Severity | Mitigation Required |
|------|----------|---------------------|
[At least 2-3 rows]

**5. Quality Score:**
Technical Completeness: [X/10]
Compliance Coverage: [X/10]
Overall Readiness: [X/10]

**6. Final Recommendation:**
[Detailed reasoning for your recommendation]

**APPROVAL RECOMMENDATION: [YES / NO / CONDITIONAL]**
- YES: Document is ready for DGM sign-off and publication.
- NO: Document requires revision before it can proceed.
- CONDITIONAL: Document may proceed ONLY IF specific conditions are met (list them).

If CONDITIONAL or NO, list EXACT changes required before approval.
"""


class AnalystAgent:
    def review_final(self, draft: str, audit_report: str) -> tuple[str, str]:
        """
        Returns (review_report_text, approval_recommendation).
        approval_recommendation is one of: 'YES', 'NO', 'CONDITIONAL'
        """
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=(
                f"TECHNICAL DRAFT:\n{draft}\n\n"
                f"COMPLIANCE AUDIT REPORT:\n{audit_report}"
            )),
        ]

        report = invoke_with_retry(
            messages,
            temperature=LLM_TEMPERATURE_DEFAULT,
            agent_name="AnalystAgent",
            fallback_msg="Final review failed — escalate to procurement manager.",
        )

        # ── Parse approval recommendation from LLM output ─────────────────
        approval_recommendation = _parse_approval(report)
        logger.info(
            f"AnalystAgent review complete. Recommendation: {approval_recommendation}"
        )
        return report, approval_recommendation


def _parse_approval(report_text: str) -> str:
    """
    Deterministically extracts YES / NO / CONDITIONAL from report text.
    Searches for the standard recommendation line first, then fallback scan.
    Returns 'NO' (conservative default) if nothing is found.
    """
    # Primary: look for the structured recommendation line
    match = re.search(
        r"APPROVAL RECOMMENDATION\s*[:\-–—]?\s*(YES|NO|CONDITIONAL)",
        report_text,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).upper()

    # Fallback: scan for standalone word near "recommend" or "verdict"
    for line in report_text.split("\n"):
        if any(kw in line.lower() for kw in ["recommend", "verdict", "decision", "approve"]):
            if re.search(r"\bYES\b", line, re.IGNORECASE):
                return "YES"
            if re.search(r"\bCONDITIONAL\b", line, re.IGNORECASE):
                return "CONDITIONAL"
            if re.search(r"\bNO\b", line, re.IGNORECASE):
                return "NO"

    logger.warning("Could not parse approval recommendation from AnalystAgent output. Defaulting to NO.")
    return "NO"
