"""
core/config.py
─────────────────────────────────────────────────────────────────────────────
Centralised configuration for the RFP Lifecycle Management System.
All tunable parameters live here — no magic numbers scattered across files.
─────────────────────────────────────────────────────────────────────────────
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── LLM ──────────────────────────────────────────────────────────────────────
LLM_MODEL          = os.getenv("LLM_MODEL", "llama3")
LLM_BASE_URL       = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_TEMPERATURE_DEFAULT    = 0.3
LLM_TEMPERATURE_COMPLIANCE = 0.0   # Deterministic for legal checks
LLM_TIMEOUT_SECONDS        = 120
LLM_MAX_RETRIES            = 3
LLM_RETRY_DELAY_SECONDS    = 5

# ── EMBEDDINGS ────────────────────────────────────────────────────────────────
EMBEDDING_MODEL    = "sentence-transformers/all-MiniLM-L6-v2"

# ── VECTOR STORE ──────────────────────────────────────────────────────────────
DATA_PATH          = os.getenv("DATA_PATH", "./data")
CHROMA_PATH        = os.getenv("CHROMA_PATH", "./chromadb_storage")
COLLECTION_NAME    = "indian_bank_rfp"
CHUNK_SIZE         = 1500
CHUNK_OVERLAP      = 250    # ~17% — safe for legal clause boundary preservation
RETRIEVAL_K        = 5      # Top-k docs for RAG context

# ── AUDIT DATABASE ────────────────────────────────────────────────────────────
AUDIT_DB_PATH      = os.getenv("AUDIT_DB_PATH", "./logs/rfp_audit.db")
LOG_FILE_PATH      = os.getenv("LOG_FILE_PATH",  "./logs/rfp_system.log")

# ── OUTPUT ────────────────────────────────────────────────────────────────────
OUTPUT_DIR         = "./output"

# ── COMPLIANCE CHECKLIST ──────────────────────────────────────────────────────
# Mandatory clause keywords per RBI IT Outsourcing Guidelines (RBI/2010-11/515)
# and CVC procurement norms. These are checked DETERMINISTICALLY before LLM.
MANDATORY_COMPLIANCE_CHECKS = [
    {
        "id": "RBI_AUDIT_RIGHTS",
        "label": "RBI Audit Rights",
        "keywords": ["audit", "right to audit", "audit rights", "inspection"],
        "rbi_ref": "RBI/2010-11/515 — Para 4(v)",
    },
    {
        "id": "DATA_LOCALISATION",
        "label": "Data Localisation",
        "keywords": ["data locali", "stored in india", "india only", "domestic server"],
        "rbi_ref": "RBI Payment Data Storage Circular 2018",
    },
    {
        "id": "INCIDENT_REPORTING",
        "label": "Incident Reporting",
        "keywords": ["incident report", "security incident", "breach notification", "cyber incident"],
        "rbi_ref": "RBI Cybersecurity Framework 2016 — Section 4",
    },
    {
        "id": "VENDOR_EXIT",
        "label": "Vendor Exit / Business Continuity",
        "keywords": ["exit management", "termination clause", "business continuity", "transition plan"],
        "rbi_ref": "RBI/2010-11/515 — Para 4(ix)",
    },
    {
        "id": "SUBCONTRACTING",
        "label": "Sub-Contracting Restrictions",
        "keywords": ["sub-contract", "subcontract", "third party", "outsourc"],
        "rbi_ref": "CVC Procurement Guidelines — Clause 7.3",
    },
    {
        "id": "SLA_DEFINITION",
        "label": "SLA / Performance Metrics",
        "keywords": ["sla", "service level", "uptime", "availability", "response time"],
        "rbi_ref": "RBI IT Risk Framework 2023 — Section 6",
    },
]
