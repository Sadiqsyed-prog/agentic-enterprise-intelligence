# Troubleshooting, GPU Tuning & Safe Reset Guide (Windows 11)

---

## 1. Resource & GPU Configuration (16 GB RAM, RTX 4050 6 GB)

| Setting | Default (Lightweight) | Optional GPU-Enhanced | Notes |
|---------|-----------------------|-----------------------|-------|
| `LLM_PROVIDER` | `deterministic_offline` | `gemini` or `openai_compatible` | Keeps 6 GB VRAM free; avoids large local LLM downloads. |
| `EMBEDDING_PROVIDER` | `local_hash` | `sentence_transformers` | `BAAI/bge-small-en-v1.5` uses ~130 MB (~0.5 GB total VRAM with PyTorch). |
| `RERANKER_PROVIDER` | `lexical_cross` | `cross_encoder` | `ms-marco-MiniLM-L-6-v2` uses ~90 MB. |
| `EMBEDDING_DEVICE` | `auto` | `cuda` or `cpu` | Automatically uses CPU if CUDA drivers/torch-cuda are absent. |

---

## 2. Common Windows 11 Issues & Fixes

1. **Docker Desktop not running / PostgreSQL port 5432 conflict**
   - *Symptom*: Connection refused on `localhost:5432`.
   - *Fix*: Either start Docker Desktop and run `docker compose up -d db`, OR leave `.env` on the default SQLite URLs (`sqlite:///./data/aei_app.db` and `sqlite:///./data/aei_analytics.db`) for instant local operation without Docker.
2. **PowerShell script execution policy error (`running scripts is disabled`)**
   - *Fix*: Run with `powershell -ExecutionPolicy Bypass -File .\03_deploy\scripts\...`.
3. **CORS error between Vite (`:5173`) and FastAPI (`:8000`)**
   - *Fix*: Verify `CORS_ORIGINS` in `.env` matches the exact browser origin (`http://localhost:5173`).
4. **External LLM quota or network failure**
   - *Fix*: Switch `LLM_PROVIDER=deterministic_offline` in `.env` and restart the backend; retrieval, AST SQL validation, charts, and citations continue operating deterministically.

---

## 3. Safe Non-Destructive Reset Guidance

- **Clear only uploaded runtime test files & local SQLite demo DBs** (preserves source code, sample data, and git history):
  Use `.\03_deploy\scripts\reset_demo.ps1` (requires explicit `-ConfirmReset` switch so accidental double-clicks never wipe data).
- **Reset Docker PostgreSQL volume cleanly** (explicit opt-in only):
  ```powershell
  docker compose down
  # Only add `-v` when you intentionally want to erase the Postgres pgvector volume:
  docker compose down -v
  ```
