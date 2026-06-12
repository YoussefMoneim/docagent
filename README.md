# DocTriage — Agentic Document Processing System

> A LangGraph multi-agent pipeline that classifies, extracts, validates, and makes routing decisions on documents — with human-in-the-loop approval, automatic recovery, and a tool-calling chat interface.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1A1A2E)](https://github.com/langchain-ai/langgraph)
[![OpenAI](https://img.shields.io/badge/GPT--4o-OpenAI-412991?logo=openai&logoColor=white)](https://openai.com)
[![JavaScript](https://img.shields.io/badge/Frontend-Vanilla_JS-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

## The Problem

Document processing in medical and enterprise organisations — especially in the MENA region — involves thousands of invoices, national IDs, and contracts daily, in Arabic and English. Manual triage doesn't scale. A single-LLM call doesn't give you auditability, recovery, or human oversight.

DocTriage is a proper multi-agent system with routing logic, retry loops, adversarial review, and a full audit trail.

## Architecture

This is a **LangGraph state machine**, not a prompt chain. Each node is a specialized agent. The graph routes between them based on real state — confidence scores, missing fields, validation results.

```
                    ┌─────────────┐
                    │  CLASSIFIER │  Identifies doc type + language
                    │  (router)   │  Routes on confidence threshold
                    └──────┬──────┘
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
   ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
   │INVOICE AGENT │ │  ID AGENT    │ │UNKNOWN AGENT │
   │Invoice schema│ │EN+AR support │ │→ flag human  │
   └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
          └────────┬────────┘               │
                   ▼                        │
           ┌──────────────┐                 │
           │  VALIDATOR   │◄────────┐       │
           │ Business rules│        │       │
           └──────┬───────┘        │       │
                  │                │       │
          pass?   │ fail + missing?│       │
                  │                │       │
           ┌──────┴───────┐ ┌──────┴──────┐│
           │              │ │RECOVERY AGENT││  ← retries once
           │              │ │infers fields ││
           │              │ └─────────────┘│
           ▼              ▼                │
    ┌──────────────┐      └────────────────┘
    │DECISION AGENT│  Weighs all evidence → APPROVE / FLAG / REJECT
    └──────┬───────┘
           ▼
    ┌──────────────┐
    │   REVIEWER   │  Adversarial agent — challenges every decision
    └──────┬───────┘
           │
     clear?│ flagged?
           │
    ┌──────┴───────┐   ┌──────────────────┐
    │     END      │   │  HUMAN APPROVAL  │  ← graph pauses here
    └──────────────┘   │  approve/reject  │
                       └──────────────────┘
```

## Agents

| Agent | Pattern | What it does |
|-------|---------|-------------|
| Classifier | Routing node | Identifies doc type + language, routes on confidence (<70% → Unknown) |
| Invoice Specialist | Tool-use | Extracts 9 invoice fields using invoice-specific schema |
| ID Specialist | Tool-use | Extracts 8 ID fields, handles Arabic + English natively |
| Unknown Handler | Passthrough | Flags unidentifiable docs directly to human review |
| Validator | Rule engine | Runs document-type business rules (14-digit ID check, VAT math, expiry) |
| Recovery Agent | Retry loop | Infers missing fields from document context — one attempt, then continues |
| Decision Agent | Evaluator | Synthesizes all evidence into APPROVED / FLAGGED / REJECTED |
| Reviewer | Adversarial | Independently challenges the Decision Agent — can overturn |
| Human Approval | HITL pause | `interrupt_before` hook — graph literally pauses for human input |

## State Machine

The graph uses LangGraph's `StateGraph` with typed state shared across all agents:

```python
class DocumentState(TypedDict):
    # Input
    doc_id, doc_text, doc_name
    # Classifier output
    doc_type, language, confidence
    # Extraction
    extracted_fields, missing_fields
    # Validation
    validation_passed, validation_checks
    # Recovery
    recovery_attempted, recovery_notes
    # Decision
    agent_decision, agent_reasoning
    reviewer_agreed, reviewer_objection, final_decision
    # Control
    needs_human, human_approved
```

## Batch Results (from executed notebook)

```
DOC001  invoice_cairo_pharma.pdf        ✅ APPROVED
DOC002  national_id_ahmed.jpg           ✅ APPROVED
DOC003  invoice_missing_fields.pdf      ❌ REJECTED  (recovery attempted, 6 fields unrecoverable)
DOC004  arabic_id_fatima.jpg            ✅ APPROVED  (Arabic → extracted + translated)
```

## Chat Agent

A separate tool-calling agent lets you query and edit documents in natural language:

```python
chat_agent("What is Ahmed's date of birth?")
# → query_documents() → "January 15, 1999, Cairo governorate"

chat_agent("Edit Ahmed's department to Surgery")
# → list_documents() → edit_document(DOC002, department, Surgery)
# → "✅ Updated DOC002: 'department' is now 'Surgery'"

chat_agent("Show me the full audit log for DOC002")
# → get_audit_log(DOC002) → full timestamped trail including the edit
```

**Tools available:** `query_documents`, `edit_document`, `list_documents`, `get_audit_log`

## Document Types Supported

| Type | Languages | Key Fields |
|------|-----------|------------|
| Invoice | English | Invoice #, vendor, VAT, total, due date, payment terms |
| National ID | English + Arabic | Name, 14-digit Egyptian ID, DOB, governorate, expiry |
| Contract | English | Parties, reference, dates, governing law |

## Quick Start

```bash
git clone https://github.com/YoussefMoneim/doctriage.git
cd doctriage

pip install openai langgraph langchain-core langchain-openai

# Set your API key
export OPENAI_API_KEY=sk-...

# Open the notebook
jupyter notebook Agentic_Document_System_v2.ipynb
```

Or run the web UI demo locally (no backend needed — calls OpenAI directly via proxy):

```bash
# Set OPENAI_API_KEY in a .env file, then:
npm install -g netlify-cli && netlify dev
# Open http://localhost:8888
```

## Project Structure

```
├── Agentic_Document_System_v2.ipynb   # Full LangGraph system (7 agents + chat)
├── document_agent_ui.html             # Web demo UI
├── netlify/
│   └── functions/
│       └── claude.js                  # Serverless proxy for API key security
└── netlify.toml
```

## Key Design Decisions

**Why LangGraph over a prompt chain?** The recovery loop (`validator → recovery_agent → validator`) can't be expressed as a linear chain. LangGraph's conditional edges let the graph genuinely retry — not just tell the LLM to try again in the same prompt.

**Why a Reviewer agent?** A single decision agent anchors on its first read. The Reviewer starts fresh from the same evidence and can overturn. In production document processing, dual-agent review cuts false approval rates significantly.

**Why `interrupt_before` for human approval?** The graph pauses mid-execution — state is serialized and resumed when the human responds. This is real human-in-the-loop, not a post-hoc check.

## Audit Trail

Every agent action is logged with timestamps. In production (medical/pharma context) this is a compliance requirement — you need to know which agent made which decision and when.

```
[2026-06-09 20:57:00] CLASSIFIER: Analyzing document type...
[2026-06-09 20:57:03] CLASSIFIER: → invoice (100% confidence)
[2026-06-09 20:57:03] INVOICE_AGENT: Extracting invoice fields...
[2026-06-09 20:57:04] INVOICE_AGENT: → 9 fields found, 0 missing
[2026-06-09 20:57:04] VALIDATOR: Running validation checks...
[2026-06-09 20:57:10] VALIDATOR: → PASSED
[2026-06-09 20:57:11] DECISION: → APPROVED
[2026-06-09 20:57:11] REVIEWER: → Agreed with agent decision
```

**Youssef Abdelmoneim** · Computer Engineering, American University of Sharjah
