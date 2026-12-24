# System Architecture & Data Flow

> **Project**: Agentic Enterprise Intelligence System Using Hybrid Retrieval-Augmented Generation and Large Language Models  
> **Academic Context**: Aditya College of Engineering — Dept. of CSE — AY 2026–27 — Batch CS20

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["React + TypeScript Dashboard (01_source/frontend)"]
        UI_Auth["Auth & Role Banner"]
        UI_Chat["Intelligence Workspace + Trace Drawer"]
        UI_Docs["Document Manager (Upload / Metadata)"]
        UI_Analytics["Analytics Explorer + NL-to-SQL"]
        UI_Eval["Evaluation & Governance Console"]
    end

    subgraph API["FastAPI Modular Backend (01_source/backend)"]
        Gateway["REST API v1 + JWT Auth + RBAC + Rate Limiter + CORS"]
        Ingest["Ingestion Service\n(PDF / DOCX / TXT / MD / CSV / XLSX)"]
        Hybrid["Hybrid Retrieval Engine\n(pgvector Cosine + BM25 + RRF + Reranker)"]
        Orchestrator["LangGraph StateGraph Orchestrator"]
        SafeSQL["NL-to-SQL + sqlglot AST Policy Gate"]
        Reports["Report Exporter (PDF / CSV)"]
        Audit["Audit Trail Service"]
    end

    subgraph Storage["Data & Vector Persistence"]
        AppDB[("Primary DB\nPostgreSQL 16 + pgvector\n(or SQLite local fallback)")]
        ReadOnlyDB[("Read-Only Analytics DB\naei_readonly role / RO URI")]
        FileStore["Local Validated Upload Store\n(UUID-prefixed, non-public)"]
    end

    subgraph Providers["Configurable Model Providers"]
        LLM["LLM Provider Abstraction\ndeterministic_offline | Gemini | OpenAI-Compatible"]
        Embed["Embedding Abstraction\nlocal_hash (384d) | BGE-small | API"]
    end

    Client -->|HTTPS / JSON + Bearer JWT| Gateway
    Gateway --> Ingest
    Gateway --> Orchestrator
    Gateway --> SafeSQL
    Gateway --> Reports
    Gateway --> Audit

    Ingest --> Embed
    Ingest --> FileStore
    Ingest --> AppDB

    Orchestrator --> Hybrid
    Orchestrator --> SafeSQL
    Orchestrator --> LLM

    Hybrid --> Embed
    Hybrid --> AppDB

    SafeSQL -->|SELECT-only, Allowlisted, Timeout| ReadOnlyDB
    Audit --> AppDB
```

---

## 2. Document Ingestion & Hybrid Query Data Flow

```mermaid
flowchart LR
    Upload["1. Upload Document\n(PDF/DOCX/TXT/MD/CSV/XLSX)"] --> Validate["2. Validate Extension,\nMagic Bytes, Size <= 15MB"]
    Validate --> Store["3. Save Safe UUID File\n+ Compute SHA-256"]
    Store --> Parse["4. Extract Text with Provenance\n(Page / Section / Sheet / Row Range)"]
    Parse --> Chunk["5. Metadata-Aware Chunking\n(750 chars, 120 overlap)"]
    Chunk --> Embed["6. Generate 384-d Embeddings\n+ Persist to DocumentChunks"]

    Query["User Query + Mode"] --> Vector["Vector Search\n(Cosine Similarity)"]
    Query --> BM25["BM25 Lexical Search\n(Rank-BM25 Tokenizer)"]
    Vector --> RRF["Reciprocal Rank Fusion (RRF)\nWeighted Vector + BM25"]
    BM25 --> RRF
    RRF --> Rerank["Optional Reranker\n(lexical_cross / cross_encoder)"]
    Rerank --> Provenance["Provenance-Tagged Evidence\n[C1..Ck]"]
```

---

## 3. Architectural Design Principles

1. **Deterministic Tools vs. LLM Decisions**: Document parsing, BM25/vector search, RRF fusion, AST SQL validation, read-only SQL execution, and citation verification are 100% deterministic Python code. LLMs are only used for optional intent refinement, NL-to-SQL candidate drafting (still gated by AST checks), and grounded natural-language synthesis.
2. **Hardware Efficiency (16 GB RAM / RTX 4050 6 GB)**: Embedding dimensions are standardized at `384` so vector indexes remain small in memory and disk, while `local_hash` embeddings and `deterministic_offline` synthesis allow instant zero-GPU / zero-network startup.
3. **Graceful Database Portability**: Production deploys against PostgreSQL 16 + `pgvector` with separate `aei_app` and `aei_readonly` roles; local Windows development and automated tests can also run seamlessly against SQLite without requiring Docker to be running beforehand.
