"""
agents/lawyer.py
─────────────────────────────────────────────────────────────────────────────
Chief Compliance Officer agent.

MAJOR UPGRADE — Two-layer compliance architecture:
  Layer 1 (Deterministic): ComplianceChecker runs keyword-based mandatory
           clause verification. Pass/Fail is NOT probabilistic.
  Layer 2 (LLM Commentary): LawyerAgent provides contextual audit report
           grounded in ChromaDB-retrieved RBI/CVC reference documents.

The final audit report combines both layers. An LLM cannot override a
Layer 1 FAIL — missing mandatory clauses are always flagged as CRITICAL.
─────────────────────────────────────────────────────────────────────────────
"""

import logging
from typing import List

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma

from core.llm_client import invoke_with_retry
from core.compliance_checker import ComplianceChecker
from core.config import (
    CHROMA_PATH, COLLECTION_NAME, EMBEDDING_MODEL,
    RETRIEVAL_K, LLM_TEMPERATURE_COMPLIANCE,
)

logger = logging.getLogger("rfp_system")

LLM_SYSTEM_PROMPT = """\
You are the Chief Compliance Officer at Indian Bank, with 20 years of RBI regulatory experience.

You have been given:
  A) A DETERMINISTIC COMPLIANCE PRE-CHECK REPORT (mandatory clause verification)
  B) REFERENCE MATERIAL from RBI circulars and SBI tender documents
  C) A TECHNICAL DRAFT to audit

Your task:
1. Review the pre-check report — do NOT contradict its PASS/FAIL verdicts.
2. For each FAILED check, provide the exact recommended clause text.
3. For PASSED checks, confirm adequacy and suggest strengthening language if needed.
4. Identify any additional regulatory risks not covered by the pre-check.
5. Cite specific RBI circular numbers or CVC guideline sections where applicable.

RESPOND IN THIS EXACT FORMAT:

### COMPLIANCE AUDIT REPORT

**Pre-Check Summary:** [Restate score from deterministic check]

**Critical Issues (Mandatory Insertions Required):**
[List each failed check with recommended clause text]

**Observations on Existing Clauses:**
[Commentary on passed checks — adequacy assessment]

**Additional Regulatory Risks:**
[Any risks identified from reference material not in pre-check]

**Recommended Actions:**
[Numbered list of specific actions before publication]

**Regulatory References:**
[List all cited RBI/CVC references]
"""


class LawyerAgent:
    def __init__(self):
        self._checker = ComplianceChecker()
        self._embeddings = None
        self._db = None

    def _get_db(self) -> Chroma:
        """Lazy-load ChromaDB to avoid startup failure if DB is not yet populated."""
        if self._db is None:
            if self._embeddings is None:
                self._embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
            self._db = Chroma(
                persist_directory=CHROMA_PATH,
                embedding_function=self._embeddings,
                collection_name=COLLECTION_NAME,
            )
        return self._db

    def _retrieve_context(self, draft_text: str) -> tuple[str, int]:
        """Returns (context_text, num_docs_retrieved)."""
        try:
            db = self._get_db()
            docs = db.similarity_search(draft_text, k=RETRIEVAL_K)
            if not docs:
                return "No reference documents found in knowledge base.", 0
            context = "\n\n---\n\n".join(
                f"[Source: {d.metadata.get('source', 'unknown')} | "
                f"Page: {d.metadata.get('page', '?')}]\n{d.page_content}"
                for d in docs
            )
            return context, len(docs)
        except Exception as exc:
            logger.error(f"LawyerAgent ChromaDB retrieval failed: {exc}")
            return f"Knowledge base retrieval failed: {exc}", 0

    def audit_compliance(self, draft_text: str) -> tuple[str, int, bool]:
        """
        Returns (full_audit_report, num_docs_retrieved, deterministic_pass).
        The boolean deterministic_pass is used by the graph to decide
        whether the draft needs revision before analyst review.
        """
        # ── Layer 1: Deterministic check ────────────────────────────────────
        pre_check = self._checker.run(draft_text)
        pre_check_text = pre_check.to_structured_text()
        logger.info(
            f"LawyerAgent pre-check: {pre_check.passed_checks}/{pre_check.total_checks} "
            f"passed (score={pre_check.score}%)"
        )

        # ── Layer 2: RAG-grounded LLM commentary ────────────────────────────
        context, num_docs = self._retrieve_context(draft_text)

        messages = [
            SystemMessage(content=LLM_SYSTEM_PROMPT),
            HumanMessage(content=(
                f"DETERMINISTIC PRE-CHECK REPORT:\n{pre_check_text}\n\n"
                f"REFERENCE MATERIAL FROM KNOWLEDGE BASE:\n{context}\n\n"
                f"TECHNICAL DRAFT TO AUDIT:\n{draft_text}"
            )),
        ]

        llm_report = invoke_with_retry(
            messages,
            temperature=LLM_TEMPERATURE_COMPLIANCE,
            agent_name="LawyerAgent",
            fallback_msg="LLM compliance commentary unavailable — deterministic report is authoritative.",
        )

        # ── Combine both layers ──────────────────────────────────────────────
        full_report = (
            f"{pre_check_text}\n\n"
            f"{'─' * 60}\n"
            f"LLM COMPLIANCE COMMENTARY (RAG-grounded, {num_docs} reference docs):\n"
            f"{'─' * 60}\n\n"
            f"{llm_report}"
        )

        logger.info(
            f"LawyerAgent audit complete. Deterministic pass={pre_check.overall_pass}, "
            f"RAG docs={num_docs}"
        )
        return full_report, num_docs, pre_check.overall_pass
