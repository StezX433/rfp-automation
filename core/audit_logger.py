"""
core/audit_logger.py
─────────────────────────────────────────────────────────────────────────────
Immutable audit trail for every agent action in the RFP pipeline.

Two layers:
  1. SQLite database  — structured, queryable, append-only by design
  2. Rotating file log — human-readable, survives DB corruption

EVERY node in the LangGraph workflow must call AuditLogger.log_action().
─────────────────────────────────────────────────────────────────────────────
"""

import sqlite3
import logging
import hashlib
import json
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from typing import Optional

from core.config import AUDIT_DB_PATH, LOG_FILE_PATH


# ── FILE LOGGER ───────────────────────────────────────────────────────────────

def _build_file_logger() -> logging.Logger:
    os.makedirs(os.path.dirname(LOG_FILE_PATH), exist_ok=True)
    logger = logging.getLogger("rfp_system")
    if not logger.handlers:
        logger.setLevel(logging.DEBUG)
        # Rotating: max 5 MB × 3 backups
        fh = RotatingFileHandler(LOG_FILE_PATH, maxBytes=5 * 1024 * 1024, backupCount=3)
        fh.setLevel(logging.DEBUG)
        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        logger.addHandler(ch)
    return logger


file_logger = _build_file_logger()


# ── SQLITE AUDIT DB ───────────────────────────────────────────────────────────

def _init_db():
    os.makedirs(os.path.dirname(AUDIT_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(AUDIT_DB_PATH)
    cur = conn.cursor()

    # Agent action log — primary audit table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rfp_audit_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      TEXT    NOT NULL,
            timestamp_utc   TEXT    NOT NULL,
            agent_name      TEXT    NOT NULL,
            action          TEXT    NOT NULL,
            input_hash      TEXT,
            input_summary   TEXT,
            output_summary  TEXT,
            status          TEXT    NOT NULL DEFAULT 'SUCCESS',
            error_detail    TEXT,
            model_name      TEXT,
            retrieval_docs  INTEGER
        )
    """)

    # Corrigendum version table — tracks every RFP amendment
    cur.execute("""
        CREATE TABLE IF NOT EXISTS corrigendum_log (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id          TEXT    NOT NULL,
            timestamp_utc       TEXT    NOT NULL,
            rfp_title           TEXT,
            version_no          INTEGER NOT NULL DEFAULT 1,
            original_clause     TEXT,
            amended_clause      TEXT,
            reason_for_change   TEXT,
            approved_by         TEXT    DEFAULT 'PENDING'
        )
    """)

    # Vendor query log — tracks every vendor Q&A interaction
    cur.execute("""
        CREATE TABLE IF NOT EXISTS vendor_query_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      TEXT    NOT NULL,
            timestamp_utc   TEXT    NOT NULL,
            vendor_id       TEXT    DEFAULT 'ANONYMOUS',
            question        TEXT    NOT NULL,
            answer          TEXT,
            rfp_sections_cited TEXT,
            status          TEXT    DEFAULT 'ANSWERED'
        )
    """)

    # Approval workflow table — human-in-the-loop decisions
    cur.execute("""
        CREATE TABLE IF NOT EXISTS approval_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id      TEXT    NOT NULL,
            timestamp_utc   TEXT    NOT NULL,
            document_hash   TEXT    NOT NULL,
            ai_recommendation TEXT,
            human_decision  TEXT,
            decided_by      TEXT    DEFAULT 'SYSTEM',
            remarks         TEXT
        )
    """)

    conn.commit()
    conn.close()


_init_db()


# ── PUBLIC INTERFACE ───────────────────────────────────────────────────────────

class AuditLogger:
    """
    Thread-safe audit logger. Call log_action() from every LangGraph node.
    All writes are INSERT-only — no UPDATE or DELETE from application layer.
    """

    @staticmethod
    def _sha256(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    @staticmethod
    def _truncate(text: str, limit: int = 300) -> str:
        if not text:
            return ""
        return text[:limit] + "…" if len(text) > limit else text

    @classmethod
    def log_action(
        cls,
        session_id: str,
        agent_name: str,
        action: str,
        input_text: str = "",
        output_text: str = "",
        status: str = "SUCCESS",
        error_detail: str = "",
        model_name: str = "",
        retrieval_docs: int = 0,
    ) -> None:
        ts = cls._now()
        input_hash = cls._sha256(input_text) if input_text else ""
        input_summary = cls._truncate(input_text, 200)
        output_summary = cls._truncate(output_text, 300)

        # File log
        level = logging.ERROR if status == "ERROR" else logging.INFO
        file_logger.log(
            level,
            f"[{session_id}] AGENT={agent_name} ACTION={action} "
            f"STATUS={status} INPUT_HASH={input_hash}"
        )

        # DB insert
        try:
            conn = sqlite3.connect(AUDIT_DB_PATH)
            conn.execute("""
                INSERT INTO rfp_audit_log
                (session_id, timestamp_utc, agent_name, action,
                 input_hash, input_summary, output_summary,
                 status, error_detail, model_name, retrieval_docs)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)
            """, (
                session_id, ts, agent_name, action,
                input_hash, input_summary, output_summary,
                status, error_detail, model_name, retrieval_docs
            ))
            conn.commit()
            conn.close()
        except Exception as exc:
            file_logger.error(f"AuditLogger DB write failed: {exc}")

    @classmethod
    def log_corrigendum(
        cls,
        session_id: str,
        rfp_title: str,
        original_clause: str,
        amended_clause: str,
        reason: str,
    ) -> int:
        """Returns the new version number for this corrigendum."""
        ts = cls._now()
        try:
            conn = sqlite3.connect(AUDIT_DB_PATH)
            cur = conn.cursor()
            cur.execute(
                "SELECT MAX(version_no) FROM corrigendum_log WHERE session_id=?",
                (session_id,)
            )
            row = cur.fetchone()
            version_no = (row[0] or 0) + 1

            cur.execute("""
                INSERT INTO corrigendum_log
                (session_id, timestamp_utc, rfp_title, version_no,
                 original_clause, amended_clause, reason_for_change)
                VALUES (?,?,?,?,?,?,?)
            """, (session_id, ts, rfp_title, version_no,
                  original_clause, amended_clause, reason))
            conn.commit()
            conn.close()
            file_logger.info(
                f"[{session_id}] CORRIGENDUM v{version_no} logged for '{rfp_title}'"
            )
            return version_no
        except Exception as exc:
            file_logger.error(f"log_corrigendum failed: {exc}")
            return -1

    @classmethod
    def log_vendor_query(
        cls,
        session_id: str,
        question: str,
        answer: str,
        sections_cited: str = "",
        vendor_id: str = "ANONYMOUS",
    ) -> None:
        ts = cls._now()
        try:
            conn = sqlite3.connect(AUDIT_DB_PATH)
            conn.execute("""
                INSERT INTO vendor_query_log
                (session_id, timestamp_utc, vendor_id, question, answer, rfp_sections_cited)
                VALUES (?,?,?,?,?,?)
            """, (session_id, ts, vendor_id, question, answer, sections_cited))
            conn.commit()
            conn.close()
            file_logger.info(f"[{session_id}] VENDOR QUERY logged | vendor={vendor_id}")
        except Exception as exc:
            file_logger.error(f"log_vendor_query failed: {exc}")

    @classmethod
    def log_approval(
        cls,
        session_id: str,
        document_hash: str,
        ai_recommendation: str,
        human_decision: str,
        decided_by: str = "SYSTEM",
        remarks: str = "",
    ) -> None:
        ts = cls._now()
        try:
            conn = sqlite3.connect(AUDIT_DB_PATH)
            conn.execute("""
                INSERT INTO approval_log
                (session_id, timestamp_utc, document_hash,
                 ai_recommendation, human_decision, decided_by, remarks)
                VALUES (?,?,?,?,?,?,?)
            """, (session_id, ts, document_hash,
                  ai_recommendation, human_decision, decided_by, remarks))
            conn.commit()
            conn.close()
            file_logger.info(
                f"[{session_id}] APPROVAL DECISION={human_decision} by={decided_by}"
            )
        except Exception as exc:
            file_logger.error(f"log_approval failed: {exc}")

    @classmethod
    def get_session_audit(cls, session_id: str) -> list:
        """Fetch full audit trail for a session — used by the UI audit view."""
        try:
            conn = sqlite3.connect(AUDIT_DB_PATH)
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute(
                "SELECT * FROM rfp_audit_log WHERE session_id=? ORDER BY id",
                (session_id,)
            )
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            return rows
        except Exception as exc:
            file_logger.error(f"get_session_audit failed: {exc}")
            return []
