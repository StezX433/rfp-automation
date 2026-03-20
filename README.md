# 🏛️ Indian Bank — AI-Powered RFP Lifecycle Management System

> **Enterprise-grade, multi-agent RFP automation** built with LangGraph, FastAPI, and React.
> Fully air-gapped — powered by a local Ollama LLM. No data leaves your network.

---

## Overview

This system automates the full Request for Proposal (RFP) lifecycle for Indian Bank's IT Procurement Division. Six specialised AI agents collaborate through a LangGraph workflow to handle drafting, compliance auditing, vendor queries, corrigenda, and final review — all with a human-in-the-loop approval gate and signed PDF generation.

---

## Architecture

```
┌──────────────────────────────────────────┐
│    React Frontend  (Vite · port 5173)    │
│  Workspace · Audit Trail · Sessions      │
└──────────────┬───────────────────────────┘
               │  REST + Server-Sent Events
┌──────────────▼───────────────────────────┐
│   FastAPI Backend  (uvicorn · port 8000) │
│  /api/run  /api/audit  /api/approve      │
│  /api/events/{sid}  /api/pdf/{file}      │
└──────────────┬───────────────────────────┘
               │  Python import
┌──────────────▼───────────────────────────┐
│   LangGraph Multi-Agent Workflow         │
│   Orchestrator → Drafter → Lawyer        │
│   → Query / Corrigendum → Analyst        │
└──────────────┬───────────────────────────┘
               │
┌──────────────▼───────────────────────────┐
│   Ollama (local LLM)  +  ChromaDB        │
│   llama3 (default)  · sentence-transformers │
└──────────────────────────────────────────┘
```

---

## Agent Workflow

| Agent | Role |
|---|---|
| **Orchestrator** | Classifies the request: DRAFT / COMPLIANCE / QUERY / CORRIGENDUM |
| **Drafter** | Generates structured RFP sections with SLA, security, and exit clauses |
| **Lawyer** | Two-layer compliance audit: deterministic keyword check + RAG-grounded LLM commentary |
| **Query Agent** | Answers vendor questions grounded in the ChromaDB knowledge base |
| **Corrigendum Agent** | Issues formal CVC-format amendment notices with version tracking |
| **Analyst** | Final quality review, risk register, and YES / NO / CONDITIONAL recommendation |

The analyst's recommendation feeds a **revision loop** (max 2 iterations) before the document reaches the human approval gate.

---

## Features

- 🤖 **Animated agent pipeline** — Live visual showing which agent is active
- ⚡ **Real-time activity stream** — Server-Sent Events feed of every agent step
- ⚖️ **Two-layer compliance** — Deterministic RBI keyword checks + LLM reasoning
- 📋 **Corrigendum versioning** — Formal amendment notices tracked in SQLite
- 🏢 **Vendor query log** — Every Q&A interaction stored with section citations
- ✅ **Human approval gate** — APPROVE / REJECT with officer remarks in audit trail
- 📄 **Professional PDF** — Cover page, running headers/footers, compliance tables, sign-off page (styled to match SBI reference RFP)
- 🔒 **Immutable audit trail** — INSERT-only SQLite; no edits or deletions ever
- 📁 **Knowledge base management** — Upload RBI circulars / RFP PDFs and re-index ChromaDB

---

## Project Structure

```
rfp_upgraded/
├── agents/                   # All 6 LangGraph agent implementations (Python)
│   ├── orchestrator.py
│   ├── drafter.py
│   ├── lawyer.py
│   ├── query.py
│   ├── corrigendum.py
│   └── analyst.py
├── core/                     # Shared utilities
│   ├── config.py             # All tunable parameters
│   ├── llm_client.py         # Ollama client with retry
│   ├── compliance_checker.py # Deterministic RBI keyword checks
│   └── audit_logger.py       # SQLite audit trail
├── backend/                  # FastAPI layer (NEW)
│   ├── api.py                # All REST + SSE endpoints
│   └── pdf_generator.py      # Professional ReportLab PDF generator
├── frontend/                 # React app (NEW)
│   ├── src/
│   │   ├── App.jsx
│   │   ├── index.css         # Enterprise design system
│   │   ├── services/api.js   # All API calls
│   │   ├── components/
│   │   │   ├── AgentPipeline.jsx
│   │   │   ├── ActivityStream.jsx
│   │   │   ├── ApprovalGate.jsx
│   │   │   ├── OutputPanel.jsx
│   │   │   └── Sidebar.jsx
│   │   └── tabs/
│   │       ├── WorkspaceTab.jsx
│   │       ├── AuditTrailTab.jsx
│   │       └── SessionOverviewTab.jsx
│   └── vite.config.js
├── data/                     # Reference RFP PDFs for ChromaDB ingestion
├── logs/                     # rfp_audit.db + rfp_system.log
├── output/                   # Generated PDFs
├── main.py                   # LangGraph workflow definition
├── database.py               # Vector DB ingestion pipeline
├── app.py                    # Legacy Streamlit UI (preserved)
├── start_backend.ps1         # One-click backend launcher
├── start_frontend.ps1        # One-click frontend launcher
└── requirements.txt
```

---

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10+ | With `venv` |
| Node.js 18+ | For the React frontend |
| [Ollama](https://ollama.ai) | Running locally on port 11434 |
| `llama3` model | `ollama pull llama3` |

---

## Setup & Installation

### 1. Clone and enter the project
```powershell
cd c:\Users\kshit\Desktop\indian_bank_ai\rfp_bank_grade_project\rfp_upgraded
```

### 2. Create and activate the Python virtual environment
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Python dependencies
```powershell
pip install -r requirements.txt
```
> For CPU-only PyTorch (smaller install):
> ```powershell
> pip install torch --index-url https://download.pytorch.org/whl/cpu
> ```

### 4. Configure environment variables
```powershell
Copy-Item .env.example .env
# Edit .env if needed — defaults work out of the box with local Ollama
```

### 5. Ingest reference documents into ChromaDB
```powershell
python database.py
# Processes all PDFs in ./data/ into the vector store
```

### 6. Install frontend dependencies
```powershell
cd frontend
npm install
cd ..
```

---

## Running the System

Open **two PowerShell terminals** in the project root:

**Terminal 1 — Backend**
```powershell
.\venv\Scripts\Activate.ps1
.\start_backend.ps1
# API available at: http://localhost:8000
# Swagger docs at:  http://localhost:8000/docs
```

**Terminal 2 — Frontend**
```powershell
.\start_frontend.ps1
# UI available at: http://localhost:5173
```

Then open **http://localhost:5173** in your browser.

---

## Usage Guide

### Drafting an RFP Section
Type a requirement in the chat, e.g.:
```
Draft a clause for UPI transaction limits covering security, SLA, and RBI audit rights.
```
The Orchestrator routes to **Drafter → Lawyer → Analyst** pipeline. After the analyst recommends approval, you can approve and download a signed PDF.

### Vendor Query Handling
Enter a vendor ID in the sidebar, then ask:
```
What is the last date for bid submission and can we sub-contract the security module?
```

### Issuing a Corrigendum
```
CORRIGENDUM: The vendor must submit bids by 15 March 2026. | CHANGE: Bid deadline extended to 30 March 2026 due to public holiday.
```

### Compliance Check
```
Check this clause for RBI IT Outsourcing guideline compliance: [paste clause text]
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LLM_MODEL` | `llama3` | Ollama model name |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `DATA_PATH` | `./data` | Directory for reference PDFs |
| `CHROMA_PATH` | `./chromadb_storage` | ChromaDB persistence path |
| `AUDIT_DB_PATH` | `./logs/rfp_audit.db` | SQLite audit database |
| `LOG_FILE_PATH` | `./logs/rfp_system.log` | Rotating file log |

---

## Compliance Framework

The Lawyer agent enforces these **mandatory RBI checks** deterministically (keyword-based, not probabilistic):

| Check ID | Requirement | RBI Reference |
|---|---|---|
| `RBI_AUDIT_RIGHTS` | Bank & RBI right to audit | RBI/2010-11/515 — Para 4(v) |
| `DATA_LOCALISATION` | Data stored in India only | RBI Payment Data Storage Circular 2018 |
| `INCIDENT_REPORTING` | Cyber incident notification clause | RBI Cybersecurity Framework 2016 |
| `VENDOR_EXIT` | 90-day exit/transition plan | RBI/2010-11/515 — Para 4(ix) |
| `SUBCONTRACTING` | Sub-contracting restrictions | CVC Procurement Guidelines — 7.3 |
| `SLA_DEFINITION` | Measurable SLA / uptime | RBI IT Risk Framework 2023 |

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/run` | Run the full agent workflow |
| `GET` | `/api/events/{session_id}` | SSE real-time agent event stream |
| `GET` | `/api/audit/{session_id}` | Agent action audit trail |
| `GET` | `/api/audit/{session_id}/approvals` | Human approval decisions |
| `GET` | `/api/audit/{session_id}/vendor-queries` | Vendor Q&A log |
| `GET` | `/api/audit/{session_id}/corrigenda` | Corrigendum version history |
| `GET` | `/api/sessions` | All sessions summary |
| `POST` | `/api/approve` | Log approval/rejection + generate PDF |
| `GET` | `/api/pdf/{filename}` | Download a generated PDF |
| `POST` | `/api/knowledge-base` | Upload PDF + re-index ChromaDB |

Full interactive docs: **http://localhost:8000/docs**

---

## Tech Stack

| Layer | Technology |
|---|---|
| LLM | Ollama (llama3, local, air-gapped) |
| Agent Orchestration | LangGraph |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| Vector Store | ChromaDB |
| Backend API | FastAPI + uvicorn |
| PDF Generation | ReportLab |
| Frontend | React 19 + Vite 8 |
| Audit Storage | SQLite (INSERT-only) |

---

## Security & Compliance Notes

- All LLM inference runs **locally** — no data sent to external APIs
- Audit trail is **INSERT-only** by design — no UPDATE or DELETE from the application layer
- PDFs are watermarked: `CONFIDENTIAL — FOR OFFICIAL USE ONLY`
- Human approval is **mandatory** before any PDF is signed and published
- Session IDs provide full traceability across all agent actions

---

## License

Internal use only — Indian Bank IT Procurement Division.
Not for public distribution.
