# 🏛️ Indian Bank — Multi-Agent RFP Lifecycle Management System

> Automating RFP drafting, compliance auditing, vendor query handling, and corrigendum management using a multi-agent AI pipeline built with LangGraph, local LLM (Ollama/Llama3), and ChromaDB.

---

## Architecture Overview

```
User Query
    │
    ▼
┌─────────────┐
│ ORCHESTRATOR │  Classifies request → DRAFT / QUERY / COMPLIANCE / CORRIGENDUM
└──────┬──────┘
       │
   ┌───┴──────────────────────────────────┐
   │           │              │           │
   ▼           ▼              ▼           ▼
DRAFTER     QUERY        LAWYER      CORRIGENDUM
   │        AGENT         AGENT         AGENT
   │           │              │           │
   ▼           └──────┬───────┘           │
LAWYER                ▼                   │
AGENT            ANALYST                  │
   │              AGENT ◄─────────────────┘
   ▼                │
ANALYST             │
AGENT               ▼
   │              END (or revision loop if NO/CONDITIONAL)
   │
   ▼
APPROVAL GATE
(YES → PDF export | NO/CONDITIONAL → revision loop, max 2)
```

### Agent Responsibilities

| Agent | Role | Key Behaviour |
|-------|------|---------------|
| **Orchestrator** | Request classification | Routes to correct specialist; validates output; defaults to DRAFT |
| **DrafterAgent** | RFP section writing | Structured 9-section output; SLAs; mandatory banking clauses prompted |
| **LawyerAgent** | Compliance auditing | **Layer 1**: Deterministic keyword checker (6 RBI/CVC rules); **Layer 2**: RAG-grounded LLM commentary |
| **QueryAgent** | Vendor Q&A | RAG retrieval from RFP knowledge base; structured answer with section citations; logged to vendor_query_log |
| **CorrigendumAgent** | Amendment notices | CVC-format corrigendum table; version-tracked in corrigendum_log |
| **AnalystAgent** | Final review | Executive summary; risk register; parses YES/NO/CONDITIONAL from LLM output |

---

## Compliance Architecture

### Two-Layer Compliance Check (LawyerAgent)

```
Draft Text
    │
    ├─→ Layer 1: ComplianceChecker (DETERMINISTIC)
    │       Keyword scan against 6 mandatory clauses:
    │       - RBI Audit Rights        (RBI/2010-11/515)
    │       - Data Localisation       (RBI 2018 Circular)
    │       - Incident Reporting      (RBI Cybersecurity 2016)
    │       - Vendor Exit Plan        (RBI/2010-11/515)
    │       - Sub-contracting Limits  (CVC Guidelines)
    │       - SLA Definitions         (RBI IT Risk 2023)
    │       → PASS / FAIL (not probabilistic)
    │
    └─→ Layer 2: LLM Commentary (RAG-grounded)
            ChromaDB similarity search (k=5, overlap=250)
            Context: real SBI/RBI tender documents
            → Clause recommendations, risk flags, regulatory references
```

### Audit Trail (4 Tables)

| Table | Purpose |
|-------|---------|
| `rfp_audit_log` | Every agent action with input hash, output summary, timestamp |
| `approval_log` | Human APPROVE/REJECT decisions with officer name and remarks |
| `vendor_query_log` | All vendor Q&A interactions with sections cited |
| `corrigendum_log` | Version history of every RFP amendment |

All writes are **INSERT-only** — no UPDATE or DELETE from the application layer.

---

## Project Structure

```
rfp_project/
├── main.py                    # LangGraph workflow (all 6 agents wired)
├── app.py                     # Streamlit UI
├── database.py                # ChromaDB ingestion pipeline
├── requirements.txt
├── .env.example               # Copy to .env — never commit .env
├── .gitignore
│
├── agents/
│   ├── __init__.py
│   ├── orchestrator.py        # Request classifier
│   ├── drafter.py             # RFP section writer
│   ├── lawyer.py              # Two-layer compliance auditor
│   ├── query.py               # Vendor Q&A handler
│   ├── corrigendum.py         # Amendment notice generator
│   └── analyst.py             # Final review + approval parsing
│
├── core/
│   ├── __init__.py
│   ├── config.py              # All configuration (single source of truth)
│   ├── audit_logger.py        # SQLite audit trail + rotating file log
│   ├── compliance_checker.py  # Deterministic rule engine
│   └── llm_client.py          # Resilient LLM wrapper (retry + fallback)
│
├── data/                      # RBI circulars, SBI RFP PDFs (not committed)
├── chromadb_storage/          # Vector store (not committed — regenerate)
├── logs/                      # rfp_audit.db + rfp_system.log (not committed)
└── output/                    # Generated PDFs (not committed)
```

---

## Setup & Running

### Prerequisites

1. **Python 3.11+**
2. **Ollama** running locally with Llama3 pulled:
   ```bash
   ollama pull llama3
   ollama serve          # Should be running at http://localhost:11434
   ```

### Installation

```bash
# 1. Clone / unzip the project
cd rfp_project

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Install dependencies (CPU-only torch recommended for local use)
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env if needed (defaults work for local Ollama)

# 5. Ingest RFP reference documents into ChromaDB
# Place your RBI circulars / SBI RFP PDFs into ./data/
python database.py

# 6. Run the Streamlit UI
streamlit run app.py

# (Optional) Run the CLI workflow directly
python main.py
```

---

## Key Design Decisions

### Why LangGraph (not CrewAI / AutoGen)?
This workflow is a **state machine**, not an open-ended conversation. LangGraph's `StateGraph` provides:
- Deterministic conditional routing (`add_conditional_edges`)
- Typed shared state (`AgentState` TypedDict) across all agents
- Explicit revision loop with guard (`MAX_REVISION_LOOPS = 2`)
- Auditable graph topology — every path is documented

### Why Local LLM (Ollama)?
- **RBI Data Localisation**: Procurement data cannot be sent to third-party cloud APIs
- **Data Privacy**: RFP drafts may contain sensitive financial/operational information
- **Air-gapped deployment**: Compatible with bank's internal network requirements

### Why Deterministic Pre-Check Before LLM?
LLMs are probabilistic and can hallucinate regulatory citations. The `ComplianceChecker` provides:
- **Guaranteed detection** of missing mandatory clauses (keyword-based, 100% deterministic)
- **Audit-defensible** pass/fail — not reliant on LLM confidence
- LLM layer adds **contextual commentary** on top, not instead of, rule verification

---

## Regulatory References

| Reference | Coverage in System |
|-----------|-------------------|
| RBI/2010-11/515 (IT Outsourcing) | Audit rights, vendor exit, sub-contracting |
| RBI Payment Data Storage 2018 | Data localisation check |
| RBI Cybersecurity Framework 2016 | Incident reporting clause |
| RBI IT Risk & Cybersecurity 2023 | SLA requirements |
| CVC Procurement Guidelines | Corrigendum format, sub-contracting norms |

---

## What a Bank Auditor Would Check

- [x] Every agent action timestamped and logged (`rfp_audit_log`)
- [x] Human approval recorded with officer name (`approval_log`)
- [x] Vendor interactions traceable (`vendor_query_log`)
- [x] Corrigendum version history (`corrigendum_log`)
- [x] Compliance pre-check is deterministic (not LLM-only)
- [x] Local LLM — no data leaves the bank network
- [x] No secrets in source control (`.env` in `.gitignore`)
- [x] PDF output stamped with session ID and approving officer

---

*Built for Indian Bank IT Procurement Division — Internal Use Only*
#   r f p - a u t o m a t i o n  
 