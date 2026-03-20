"""
backend/api.py
─────────────────────────────────────────────────────────────────────────────
FastAPI backend for the Indian Bank RFP Lifecycle Management System.

Exposes the LangGraph multi-agent workflow as a REST + SSE API consumed
by the React frontend. All agent logic remains in Python (main.py / agents/).
─────────────────────────────────────────────────────────────────────────────
"""

import os
import sys
import uuid
import sqlite3
import hashlib
import logging
import asyncio
import json
from typing import Optional, List
from datetime import datetime

# ── Ensure project root is on path so we can import main, agents, core ───────
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from main import app as workflow_app
from database import update_vector_db
from core.audit_logger import AuditLogger, AUDIT_DB_PATH
from core.config import OUTPUT_DIR
from backend.pdf_generator import generate_pdf

# ── Logging ───────────────────────────────────────────────────────────────────
logger = logging.getLogger("rfp_api")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── FastAPI app ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Indian Bank RFP AI System",
    description="Multi-agent RFP lifecycle management powered by LangGraph",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                   "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory event store for SSE ────────────────────────────────────────────
# Maps session_id → list of event dicts
_event_store: dict[str, list] = {}


def _push_event(session_id: str, event: dict):
    if session_id not in _event_store:
        _event_store[session_id] = []
    _event_store[session_id].append(event)


# ── Pydantic models ───────────────────────────────────────────────────────────

class RunRequest(BaseModel):
    user_query: str
    vendor_id: str = "ANONYMOUS"
    rfp_title: str = "RFP — IT Procurement 2026"
    session_id: Optional[str] = None

class ApproveRequest(BaseModel):
    session_id: str
    decision: str                    # "APPROVED" | "REJECTED"
    officer_name: str = "OFFICER"
    remarks: str = ""
    ai_recommendation: str = "—"
    document_hash: str = ""
    content: str = ""                # text to convert to PDF on approval
    rfp_title: str = "Indian Bank RFP"
    category: str = "DRAFT"


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "Indian Bank RFP AI System", "version": "2.0.0"}


# ── Run workflow ──────────────────────────────────────────────────────────────

@app.post("/api/run")
async def run_workflow(req: RunRequest):
    """
    Invoke the LangGraph multi-agent workflow and return the full result.
    Also pushes agent-step events into the SSE event store.
    """
    sid = req.session_id or str(uuid.uuid4())[:8].upper()
    _event_store[sid] = []   # reset events for this session

    def _emit(agent: str, status: str, message: str = ""):
        _push_event(sid, {
            "agent": agent,
            "status": status,   # "active" | "done" | "error"
            "message": message,
            "timestamp": datetime.utcnow().isoformat(),
        })

    _emit("Orchestrator", "active", "Routing your request…")

    try:
        # LangGraph invoke (synchronous — run in thread pool to avoid blocking)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: workflow_app.invoke({
                "user_query":  req.user_query,
                "vendor_id":   req.vendor_id or "ANONYMOUS",
                "rfp_title":   req.rfp_title,
                "session_id":  sid,
            })
        )

        # Push agent completion events based on history
        for entry in result.get("history", []):
            if "[Orchestrator]" in entry:
                _emit("Orchestrator", "done", entry)
            elif "[DrafterAgent]" in entry:
                _emit("DrafterAgent", "done", entry)
            elif "[LawyerAgent]" in entry:
                _emit("LawyerAgent", "done", entry)
            elif "[QueryAgent]" in entry:
                _emit("QueryAgent", "done", entry)
            elif "[CorrigendumAgent]" in entry:
                _emit("CorrigendumAgent", "done", entry)
            elif "[AnalystAgent]" in entry:
                _emit("AnalystAgent", "done", entry)

        _emit("System", "done", "Workflow complete.")

        return {
            "session_id":              sid,
            "category":                result.get("category", "—"),
            "approval_recommendation": result.get("approval_recommendation", "—"),
            "compliance_passed":       result.get("compliance_passed"),
            "revision_count":          result.get("revision_count", 0),
            "final_output":            result.get("final_output", ""),
            "draft_content":           result.get("draft_content", ""),
            "audit_report":            result.get("audit_report", ""),
            "query_sections_cited":    result.get("query_sections_cited", ""),
            "corrigendum_notice":      result.get("corrigendum_notice", ""),
            "corrigendum_version":     result.get("corrigendum_version"),
            "history":                 result.get("history", []),
            "rag_docs_retrieved":      result.get("rag_docs_retrieved", 0),
        }

    except Exception as exc:
        logger.error(f"Workflow error for session {sid}: {exc}", exc_info=True)
        _emit("System", "error", str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


# ── SSE event stream ─────────────────────────────────────────────────────────

@app.get("/api/events/{session_id}")
async def stream_events(session_id: str):
    """
    Server-Sent Events stream for real-time agent activity.
    The frontend polls this while workflow_app.invoke() is running.
    Events are pushed into _event_store from run_workflow().
    """
    async def _generator():
        sent_idx = 0
        timeout  = 120  # seconds
        elapsed  = 0
        interval = 0.3  # poll interval in seconds

        while elapsed < timeout:
            events = _event_store.get(session_id, [])
            while sent_idx < len(events):
                evt = events[sent_idx]
                yield f"data: {json.dumps(evt)}\n\n"
                sent_idx += 1
                if evt.get("status") in ("done", "error") and evt.get("agent") == "System":
                    return
            await asyncio.sleep(interval)
            elapsed += interval

        yield f"data: {json.dumps({'agent':'System','status':'timeout','message':'Stream timed out'})}\n\n"

    return StreamingResponse(
        _generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


# ── Audit endpoints ───────────────────────────────────────────────────────────

@app.get("/api/audit/{session_id}")
def get_audit(session_id: str):
    rows = AuditLogger.get_session_audit(session_id)
    return {"session_id": session_id, "records": rows}


@app.get("/api/audit/{session_id}/approvals")
def get_approvals(session_id: str):
    try:
        conn = sqlite3.connect(AUDIT_DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM approval_log WHERE session_id=? ORDER BY id",
            (session_id,)
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"session_id": session_id, "approvals": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/audit/{session_id}/vendor-queries")
def get_vendor_queries(session_id: str):
    try:
        conn = sqlite3.connect(AUDIT_DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM vendor_query_log WHERE session_id=? ORDER BY id",
            (session_id,)
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"session_id": session_id, "vendor_queries": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/audit/{session_id}/corrigenda")
def get_corrigenda(session_id: str):
    try:
        conn = sqlite3.connect(AUDIT_DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM corrigendum_log WHERE session_id=? ORDER BY id",
            (session_id,)
        )
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"session_id": session_id, "corrigenda": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Sessions overview ─────────────────────────────────────────────────────────

@app.get("/api/sessions")
def get_sessions():
    try:
        conn = sqlite3.connect(AUDIT_DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("""
            SELECT
                session_id,
                COUNT(*) as total_actions,
                SUM(CASE WHEN status='ERROR' THEN 1 ELSE 0 END) as errors,
                MIN(timestamp_utc) as started_at,
                MAX(timestamp_utc) as last_action
            FROM rfp_audit_log
            GROUP BY session_id
            ORDER BY last_action DESC
            LIMIT 100
        """)
        sessions = [dict(r) for r in cur.fetchall()]
        conn.close()
        return {"sessions": sessions}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Human approval + PDF generation ──────────────────────────────────────────

@app.post("/api/approve")
def approve_rfp(req: ApproveRequest):
    """
    Log a human approval/rejection decision and optionally generate PDF.
    Returns the pdf_path if decision is APPROVED.
    """
    doc_hash = req.document_hash or hashlib.sha256(
        req.content.encode()
    ).hexdigest()[:16]

    AuditLogger.log_approval(
        session_id=req.session_id,
        document_hash=doc_hash,
        ai_recommendation=req.ai_recommendation,
        human_decision=req.decision,
        decided_by=req.officer_name,
        remarks=req.remarks,
    )

    pdf_path = None
    if req.decision == "APPROVED" and req.content:
        try:
            pdf_path = generate_pdf(
                text=req.content,
                title=req.rfp_title,
                session_id=req.session_id,
                officer_name=req.officer_name,
                approval_rec=req.ai_recommendation,
                category=req.category,
                output_dir=OUTPUT_DIR,
            )
        except Exception as exc:
            logger.error(f"PDF generation failed: {exc}", exc_info=True)
            raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")

    return {
        "decision": req.decision,
        "session_id": req.session_id,
        "decided_by": req.officer_name,
        "pdf_path": pdf_path,
        "pdf_filename": os.path.basename(pdf_path) if pdf_path else None,
    }


@app.get("/api/pdf/{filename}")
def download_pdf(filename: str):
    """Serve a previously generated PDF file."""
    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        filepath,
        media_type="application/pdf",
        filename=filename,
    )


@app.get("/api/pdf/latest/{session_id}")
def get_latest_pdf(session_id: str):
    """Return the most recently generated PDF for a session."""
    pdfs = [
        f for f in os.listdir(OUTPUT_DIR)
        if f.startswith(f"RFP_{session_id}_") and f.endswith(".pdf")
    ]
    if not pdfs:
        raise HTTPException(status_code=404, detail="No PDF found for this session")
    latest = sorted(pdfs)[-1]
    return FileResponse(
        os.path.join(OUTPUT_DIR, latest),
        media_type="application/pdf",
        filename=latest,
    )


# ── Knowledge base management ─────────────────────────────────────────────────

@app.post("/api/knowledge-base")
async def update_knowledge_base(
    session_id: str = "KM_UPDATE",
    file: Optional[UploadFile] = File(None),
):
    """
    Upload a new RBI circular / RFP PDF and/or re-index the vector DB.
    """
    if file:
        data_dir = os.getenv("DATA_PATH", "./data")
        os.makedirs(data_dir, exist_ok=True)
        save_path = os.path.join(data_dir, file.filename)
        contents = await file.read()
        with open(save_path, "wb") as f:
            f.write(contents)
        logger.info(f"Uploaded: {file.filename} ({len(contents)} bytes)")

    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: update_vector_db(session_id=session_id)
        )
        return {"status": "ok", "message": "Knowledge base updated successfully."}
    except Exception as exc:
        logger.error(f"KB update failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))
