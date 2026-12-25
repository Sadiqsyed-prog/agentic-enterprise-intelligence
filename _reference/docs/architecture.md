# System Architecture & Data Flow

> **Project**: Agentic Enterprise Intelligence System Using Hybrid Retrieval-Augmented Generation and Large Language Models

---

## 1. High-Level System Architecture

![ApexCloud Intelligence System Architecture](./media/arch_system.png)

---

## 2. Document Ingestion & Hybrid Query Data Flow

![Ingestion and Hybrid Retrieval Pipeline](./media/arch_pipelines.png)

![LangGraph Orchestration and Safe NL-to-SQL Gate](./media/arch_agent_sql.png)

---

## 3. Architectural Design Principles

1. **Deterministic Tools vs. LLM Decisions**: Document parsing, BM25/vector search, RRF fusion, AST SQL validation, read-only SQL execution, and citation verification are 100% deterministic Python code. LLMs are only used for optional intent refinement, NL-to-SQL candidate drafting (still gated by AST checks), and grounded natural-language synthesis.
2. **Hardware Efficiency (16 GB RAM / RTX 4050 6 GB)**: Embedding dimensions are standardized at `384` so vector indexes remain small in memory and disk, while `local_hash` embeddings and `deterministic_offline` synthesis allow instant zero-GPU / zero-network startup.
3. **Graceful Database Portability**: Production deploys against PostgreSQL 16 + `pgvector` with separate `aei_app` and `aei_readonly` roles; local Windows development and automated tests can also run seamlessly against SQLite without requiring Docker to be running beforehand.
