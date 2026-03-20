"""
main.py
─────────────────────────────────────────────────────────────────────────────
RFP Lifecycle Management — Multi-Agent LangGraph Workflow

ARCHITECTURE UPGRADES vs original:
  ✅ All 6 agents are now active nodes (QueryAgent & CorrigendumAgent were dead code)
  ✅ Audit logging on every node transition
  ✅ Approval field populated from parsed LLM output (was hardcoded False)
  ✅ Approval-conditional routing: CONDITIONAL/NO loops back to drafter
  ✅ Max revision loop guard (prevents infinite loops)
  ✅ Session ID propagation for full traceability
  ✅ Deterministic compliance pre-check in LawyerAgent

GRAPH TOPOLOGY:
                        ┌─────────────┐
                        │  ORCHESTRATOR│  ← entry point
                        └──────┬──────┘
            ┌──────────────────┼────────────────────┐
            │                  │                    │
          DRAFT           COMPLIANCE             QUERY       CORRIGENDUM
            │                  │                    │             │
        ┌───▼───┐         ┌────▼────┐         ┌────▼────┐  ┌────▼────┐
        │DRAFTER│         │ LAWYER  │         │  QUERY  │  │CORRIG.  │
        └───┬───┘         └────┬────┘         └────┬────┘  └────┬────┘
            │                  │                    │             │
            ▼                  ▼                    └──────┬──────┘
        ┌───────┐          ┌───────┐                       │
        │LAWYER │          │ANALYST│                       ▼
        └───┬───┘          └───┬───┘                   ┌───────┐
            │                  │                        │ANALYST│
            ▼                  │                        └───┬───┘
        ┌───────┐              │                            │
        │ANALYST│◄─────────────┘                            ▼
        └───┬───┘                                          END
            │
     ┌──────┴──────────┐
     │ approval check  │
     │  YES → END      │
     │  NO  → DRAFTER  │ (max 2 revision loops)
     │  COND→ DRAFTER  │
     └─────────────────┘
─────────────────────────────────────────────────────────────────────────────
"""

import os
import uuid
import logging
from typing import TypedDict, Optional, List, Annotated
from dotenv import load_dotenv

from langgraph.graph import StateGraph, END

from agents import (
    Orchestrator, DrafterAgent, LawyerAgent,
    QueryAgent, CorrigendumAgent, AnalystAgent,
)
from core.audit_logger import AuditLogger
from core.config import LLM_MODEL

load_dotenv()

logger = logging.getLogger("rfp_system")

MAX_REVISION_LOOPS = 2  # Guard against infinite draft ↔ lawyer loops


# ── SHARED STATE ──────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    session_id:             str
    user_query:             str
    category:               str
    vendor_id:              str         # For QUERY routing
    rfp_title:              str         # For CORRIGENDUM routing

    # Draft/audit cycle
    draft_content:          str
    audit_report:           str
    compliance_passed:      bool        # Deterministic pre-check result
    rag_docs_retrieved:     int

    # Query output
    query_answer:           str
    query_sections_cited:   str

    # Corrigendum output
    corrigendum_notice:     str
    corrigendum_version:    int

    # Final review
    final_output:           str
    approval_recommendation: str        # 'YES' | 'NO' | 'CONDITIONAL'
    revision_count:         int

    # Full decision history (partial audit trail in state)
    history:                List[str]


# ── AGENT INSTANCES ───────────────────────────────────────────────────────────

_orchestrator  = Orchestrator()
_drafter       = DrafterAgent()
_lawyer        = LawyerAgent()
_query_agent   = QueryAgent()
_corrigendum   = CorrigendumAgent()
_analyst       = AnalystAgent()


# ── NODE FUNCTIONS ────────────────────────────────────────────────────────────

def orchestrator_node(state: AgentState) -> dict:
    sid = state.get("session_id") or str(uuid.uuid4())
    query = state["user_query"]

    AuditLogger.log_action(
        session_id=sid,
        agent_name="Orchestrator",
        action="ROUTE_REQUEST",
        input_text=query,
        model_name=LLM_MODEL,
    )

    try:
        category = _orchestrator.route_request(query)
        AuditLogger.log_action(
            session_id=sid,
            agent_name="Orchestrator",
            action="ROUTE_COMPLETE",
            input_text=query,
            output_text=f"Category={category}",
            model_name=LLM_MODEL,
        )
        history_entry = f"[Orchestrator] Routed to: {category}"
    except Exception as exc:
        logger.error(f"[{sid}] Orchestrator failed: {exc}")
        AuditLogger.log_action(sid, "Orchestrator", "ROUTE_ERROR",
                                error_detail=str(exc), status="ERROR")
        category = "DRAFT"
        history_entry = f"[Orchestrator] ERROR — defaulted to DRAFT: {exc}"

    return {
        "session_id": sid,
        "category": category,
        "revision_count": state.get("revision_count", 0),
        "history": state.get("history", []) + [history_entry],
    }


def drafter_node(state: AgentState) -> dict:
    sid = state["session_id"]
    query = state["user_query"]
    rev = state.get("revision_count", 0)

    AuditLogger.log_action(sid, "DrafterAgent", "GENERATE_DRAFT",
                            input_text=query, model_name=LLM_MODEL)
    try:
        draft = _drafter.generate_draft(query)
        AuditLogger.log_action(sid, "DrafterAgent", "DRAFT_COMPLETE",
                                input_text=query, output_text=draft,
                                model_name=LLM_MODEL)
        history_entry = f"[DrafterAgent] Draft generated (revision {rev})"
    except Exception as exc:
        logger.error(f"[{sid}] DrafterAgent failed: {exc}")
        AuditLogger.log_action(sid, "DrafterAgent", "DRAFT_ERROR",
                                error_detail=str(exc), status="ERROR")
        draft = f"[DRAFT GENERATION FAILED: {exc}]"
        history_entry = f"[DrafterAgent] ERROR: {exc}"

    return {
        "draft_content": draft,
        "history": state.get("history", []) + [history_entry],
    }


def lawyer_node(state: AgentState) -> dict:
    sid = state["session_id"]
    draft = state.get("draft_content", "")

    AuditLogger.log_action(sid, "LawyerAgent", "COMPLIANCE_AUDIT_START",
                            input_text=draft, model_name=LLM_MODEL)
    try:
        audit_report, num_docs, det_pass = _lawyer.audit_compliance(draft)
        AuditLogger.log_action(
            sid, "LawyerAgent", "COMPLIANCE_AUDIT_COMPLETE",
            input_text=draft, output_text=audit_report,
            model_name=LLM_MODEL, retrieval_docs=num_docs,
        )
        history_entry = (
            f"[LawyerAgent] Audit complete. "
            f"Deterministic pass={det_pass}. RAG docs={num_docs}"
        )
    except Exception as exc:
        logger.error(f"[{sid}] LawyerAgent failed: {exc}")
        AuditLogger.log_action(sid, "LawyerAgent", "AUDIT_ERROR",
                                error_detail=str(exc), status="ERROR")
        audit_report = f"[COMPLIANCE AUDIT FAILED: {exc}]"
        num_docs = 0
        det_pass = False
        history_entry = f"[LawyerAgent] ERROR: {exc}"

    return {
        "audit_report": audit_report,
        "compliance_passed": det_pass,
        "rag_docs_retrieved": num_docs,
        "history": state.get("history", []) + [history_entry],
    }


def query_node(state: AgentState) -> dict:
    """
    FIX: QueryAgent is now a proper graph node (was dead code in original).
    """
    sid = state["session_id"]
    question = state["user_query"]
    vendor_id = state.get("vendor_id", "ANONYMOUS")

    AuditLogger.log_action(sid, "QueryAgent", "PROCESS_QUERY",
                            input_text=question, model_name=LLM_MODEL)
    try:
        answer, sections_cited = _query_agent.answer_query(question, vendor_id)
        AuditLogger.log_vendor_query(
            session_id=sid,
            question=question,
            answer=answer,
            sections_cited=sections_cited,
            vendor_id=vendor_id,
        )
        AuditLogger.log_action(sid, "QueryAgent", "QUERY_ANSWERED",
                                input_text=question, output_text=answer,
                                model_name=LLM_MODEL)
        history_entry = f"[QueryAgent] Vendor query answered. Sections cited: {sections_cited}"
    except Exception as exc:
        logger.error(f"[{sid}] QueryAgent failed: {exc}")
        AuditLogger.log_action(sid, "QueryAgent", "QUERY_ERROR",
                                error_detail=str(exc), status="ERROR")
        answer = (
            "Unable to process your query at this time. "
            "Please contact procurement@indianbank.in"
        )
        sections_cited = ""
        history_entry = f"[QueryAgent] ERROR: {exc}"

    return {
        "query_answer": answer,
        "query_sections_cited": sections_cited,
        "final_output": answer,
        "approval_recommendation": "YES",   # Queries don't require approval gate
        "history": state.get("history", []) + [history_entry],
    }


def corrigendum_node(state: AgentState) -> dict:
    """
    FIX: CorrigendumAgent is now a proper graph node (was dead code in original).
    Records corrigendum version via AuditLogger.
    """
    sid = state["session_id"]
    query = state["user_query"]
    rfp_title = state.get("rfp_title", "RFP Document")

    # Parse original clause and change requirement from query
    # Convention: user may write "CORRIGENDUM: <original> | CHANGE: <new>"
    # Fallback: treat full query as the change requirement
    original_clause = ""
    change_requirement = query
    if "| CHANGE:" in query.upper():
        parts = query.split("|")
        original_clause = parts[0].replace("CORRIGENDUM:", "").strip()
        change_requirement = parts[1].replace("CHANGE:", "").strip()

    # Log to corrigendum version table and get version number
    version_no = AuditLogger.log_corrigendum(
        session_id=sid,
        rfp_title=rfp_title,
        original_clause=original_clause,
        amended_clause=change_requirement,
        reason=f"Amendment requested via system at session {sid}",
    )

    AuditLogger.log_action(sid, "CorrigendumAgent", "GENERATE_CORRIGENDUM",
                            input_text=query, model_name=LLM_MODEL)
    try:
        notice = _corrigendum.create_amendment(
            original_clause=original_clause,
            update_requirement=change_requirement,
            rfp_title=rfp_title,
            version_no=version_no,
        )
        AuditLogger.log_action(sid, "CorrigendumAgent", "CORRIGENDUM_COMPLETE",
                                input_text=query, output_text=notice,
                                model_name=LLM_MODEL)
        history_entry = f"[CorrigendumAgent] Corrigendum v{version_no} generated for '{rfp_title}'"
    except Exception as exc:
        logger.error(f"[{sid}] CorrigendumAgent failed: {exc}")
        AuditLogger.log_action(sid, "CorrigendumAgent", "CORRIGENDUM_ERROR",
                                error_detail=str(exc), status="ERROR")
        notice = f"[CORRIGENDUM GENERATION FAILED: {exc}]"
        history_entry = f"[CorrigendumAgent] ERROR: {exc}"

    return {
        "corrigendum_notice": notice,
        "corrigendum_version": version_no,
        "final_output": notice,
        "approval_recommendation": "YES",
        "history": state.get("history", []) + [history_entry],
    }


def analyst_node(state: AgentState) -> dict:
    sid = state["session_id"]
    draft = state.get("draft_content", "")
    audit = state.get("audit_report", "")

    AuditLogger.log_action(sid, "AnalystAgent", "FINAL_REVIEW_START",
                            model_name=LLM_MODEL)
    try:
        review, approval_rec = _analyst.review_final(draft, audit)

        import hashlib
        doc_hash = hashlib.sha256(draft.encode()).hexdigest()[:16]
        AuditLogger.log_approval(
            session_id=sid,
            document_hash=doc_hash,
            ai_recommendation=approval_rec,
            human_decision="PENDING",
            decided_by="AI_ANALYST",
        )
        AuditLogger.log_action(sid, "AnalystAgent", "REVIEW_COMPLETE",
                                output_text=review, model_name=LLM_MODEL)
        history_entry = f"[AnalystAgent] Review complete. AI recommendation: {approval_rec}"
    except Exception as exc:
        logger.error(f"[{sid}] AnalystAgent failed: {exc}")
        AuditLogger.log_action(sid, "AnalystAgent", "REVIEW_ERROR",
                                error_detail=str(exc), status="ERROR")
        review = f"[FINAL REVIEW FAILED: {exc}]"
        approval_rec = "NO"
        history_entry = f"[AnalystAgent] ERROR: {exc}"

    rev_count = state.get("revision_count", 0)

    return {
        "final_output": review,
        "approval_recommendation": approval_rec,
        "revision_count": rev_count,
        "history": state.get("history", []) + [history_entry],
    }


# ── ROUTING LOGIC ─────────────────────────────────────────────────────────────

def _route_from_orchestrator(state: AgentState) -> str:
    return state["category"]


def _route_from_analyst(state: AgentState) -> str:
    """
    FIX: Approval routing is now functional (was hardcoded to False originally).
    YES       → END (publish-ready)
    NO        → drafter (full revision, if under loop limit)
    CONDITIONAL→ drafter (targeted revision, if under loop limit)
    Loop guard: if revision_count >= MAX_REVISION_LOOPS → END regardless
    """
    rec = state.get("approval_recommendation", "NO").upper()
    rev = state.get("revision_count", 0)

    if rec == "YES":
        return "approved"

    if rev >= MAX_REVISION_LOOPS:
        logger.warning(
            f"[{state['session_id']}] Max revision loops ({MAX_REVISION_LOOPS}) reached. "
            f"Forcing END with recommendation={rec}."
        )
        AuditLogger.log_action(
            state["session_id"], "System", "MAX_REVISIONS_REACHED",
            output_text=f"Forced END after {rev} revisions. Recommendation was {rec}.",
            status="WARNING",
        )
        return "approved"   # Send to END — human will decide in UI

    # Increment revision count state update happens in drafter_node implicitly
    # We return to drafter for another pass
    return "needs_revision"


def _increment_revision(state: AgentState) -> dict:
    """Thin pass-through node to increment revision counter before re-drafting."""
    sid = state["session_id"]
    new_count = state.get("revision_count", 0) + 1
    logger.info(f"[{sid}] Starting revision loop #{new_count}")
    AuditLogger.log_action(sid, "System", f"REVISION_LOOP_{new_count}",
                            input_text=state.get("approval_recommendation", ""),
                            output_text=f"Revision #{new_count} triggered")
    return {"revision_count": new_count}


# ── BUILD GRAPH ───────────────────────────────────────────────────────────────

def build_workflow() -> StateGraph:
    workflow = StateGraph(AgentState)

    # ── Register all nodes ──────────────────────────────────────────────────
    workflow.add_node("orchestrator", orchestrator_node)
    workflow.add_node("drafter",      drafter_node)
    workflow.add_node("lawyer",       lawyer_node)
    workflow.add_node("query",        query_node)          # FIX: now wired
    workflow.add_node("corrigendum",  corrigendum_node)    # FIX: now wired
    workflow.add_node("analyst",      analyst_node)
    workflow.add_node("revision_bump", _increment_revision)

    # ── Entry ───────────────────────────────────────────────────────────────
    workflow.set_entry_point("orchestrator")

    # ── Orchestrator → specialist agents ────────────────────────────────────
    workflow.add_conditional_edges(
        "orchestrator",
        _route_from_orchestrator,
        {
            "DRAFT":       "drafter",
            "COMPLIANCE":  "lawyer",
            "QUERY":       "query",
            "CORRIGENDUM": "corrigendum",
        },
    )

    # ── DRAFT pipeline: drafter → lawyer → analyst ──────────────────────────
    workflow.add_edge("drafter", "lawyer")
    workflow.add_edge("lawyer",  "analyst")

    # ── COMPLIANCE direct: lawyer → analyst ─────────────────────────────────
    # (already covered by drafter→lawyer→analyst; COMPLIANCE routes to lawyer)

    # ── Query & Corrigendum terminate after analyst review ──────────────────
    workflow.add_edge("query",       "analyst")
    workflow.add_edge("corrigendum", "analyst")

    # ── Analyst → approval routing ──────────────────────────────────────────
    workflow.add_conditional_edges(
        "analyst",
        _route_from_analyst,
        {
            "approved":       END,
            "needs_revision": "revision_bump",
        },
    )

    # ── Revision loop: bump counter → drafter ───────────────────────────────
    workflow.add_edge("revision_bump", "drafter")

    return workflow


# ── COMPILE ───────────────────────────────────────────────────────────────────

app = build_workflow().compile()


# ── CLI ENTRY ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    test_cases = [
        {
            "label": "Draft + Compliance",
            "input": {
                "user_query": "Draft a new clause for UPI transaction limits and check RBI rules.",
                "vendor_id": "",
                "rfp_title": "RFP — UPI Integration Services 2026",
            }
        },
        {
            "label": "Vendor Query",
            "input": {
                "user_query": "What is the last date for bid submission and can we sub-contract the security module?",
                "vendor_id": "VENDOR_FINTECH_42",
                "rfp_title": "RFP — UPI Integration Services 2026",
            }
        },
        {
            "label": "Corrigendum",
            "input": {
                "user_query": (
                    "CORRIGENDUM: The vendor must submit bids by 15 March 2026. "
                    "| CHANGE: The bid submission deadline is extended to 30 March 2026 "
                    "due to public holiday on the original date."
                ),
                "vendor_id": "",
                "rfp_title": "RFP — UPI Integration Services 2026",
            }
        },
    ]

    for tc in test_cases:
        print(f"\n{'═'*70}")
        print(f"TEST: {tc['label']}")
        print(f"{'═'*70}")
        result = app.invoke(tc["input"])
        print(f"\nSession ID  : {result.get('session_id')}")
        print(f"Category    : {result.get('category')}")
        print(f"Approval    : {result.get('approval_recommendation')}")
        print(f"Revisions   : {result.get('revision_count', 0)}")
        print(f"\n--- FINAL OUTPUT (truncated) ---")
        print(str(result.get("final_output", ""))[:600])
        print(f"\n--- HISTORY ---")
        for entry in result.get("history", []):
            print(f"  {entry}")
