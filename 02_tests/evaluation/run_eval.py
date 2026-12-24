"""Executable CLI evaluation runner for RAG retrieval, citation grounding, and SQL guardrails.

Usage (from repository root):
    01_source\\backend\\.venv\\Scripts\\python.exe 02_tests\\evaluation\\run_eval.py --isolated
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "01_source" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _format_markdown_scorecard(result: dict) -> str:
    m = result["metrics_json"]
    lines = [
        "# Evaluation Scorecard — Agentic Enterprise Intelligence System",
        "",
        f"- **Timestamp**: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        (
            f"- **Dataset**: `{result['dataset_name']}` "
            f"({m['cases_passed']}/{m['total_cases']} passed)"
        ),
        f"- **LLM Provider**: `{result['llm_provider']}`",
        f"- **Embedding Provider**: `{result['embedding_provider']}`",
        f"- **Reranker Provider**: `{result['reranker_provider']}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Retrieval Recall@K | {m['retrieval_recall_at_k']:.4f} |",
        f"| Retrieval Precision@K | {m['retrieval_precision_at_k']:.4f} |",
        f"| Mean Reciprocal Rank (MRR) | {m['mrr']:.4f} |",
        f"| Citation Grounding Rate | {m['citation_grounding_rate']:.4f} |",
        f"| Zero-Fabricated Citation Rate | {m['zero_fabricated_citation_pass_rate']:.4f} |",
        f"| SQL Policy Guardrail Accuracy | {m['sql_policy_accuracy']:.4f} |",
        f"| Mean Latency (ms) | {m['avg_latency_ms']:.2f} |",
        f"| P95 Latency (ms) | {m['p95_latency_ms']:.2f} |",
        f"| RAGAS Status | `{m['ragas_status']}` |",
        f"| DeepEval Status | `{m['deepeval_status']}` |",
        "",
        "## Per-Case Results",
        "",
        "| Case ID | Category | Expected | Actual | Citations | Latency (ms) | Pass |",
        "|---------|----------|----------|--------|-----------|--------------|------|",
    ]
    for row in result["details_json"]:
        status = "PASS" if row["passed"] else "FAIL"
        lines.append(
            f"| `{row['id']}` | {row['category']} | `{row['expected_grounding']}` | "
            f"`{row['actual_grounding']}` | {row['citations_count']} | "
            f"{row['latency_ms']} | {status} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run RAG & NL-to-SQL benchmark evaluation.")
    parser.add_argument(
        "--isolated",
        action="store_true",
        help="Run against a fresh temporary seeded SQLite database instead of active DB.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "_archive",
        help="Directory to write JSON and Markdown scorecard outputs.",
    )
    args = parser.parse_args()

    tmp_ctx = None
    if args.isolated:
        tmp_ctx = tempfile.TemporaryDirectory()
        tmp = Path(tmp_ctx.name)
        os.environ["DATABASE_URL"] = f"sqlite:///{(tmp / 'eval_app.db').as_posix()}"
        os.environ["ANALYTICS_DATABASE_URL"] = f"sqlite:///{(tmp / 'eval_analytics.db').as_posix()}"
        os.environ["UPLOAD_STORAGE_DIR"] = str(tmp / "uploads")
        os.environ["SEED_DEMO_DATA"] = "true"

    from app.core.config import get_settings
    from app.db.seed import run_startup_bootstrap
    from app.db.session import clear_engine_caches, get_session_factory
    from app.evaluation.harness import run_benchmark_evaluation

    get_settings.cache_clear()
    clear_engine_caches()
    run_startup_bootstrap()

    with get_session_factory()() as db:
        result = run_benchmark_evaluation(db, persist=not args.isolated)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "latest_eval_report.json"
    md_path = args.output_dir / "latest_eval_report.md"
    json_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    md_path.write_text(_format_markdown_scorecard(result), encoding="utf-8")

    print(json.dumps(result["metrics_json"], indent=2))
    print(f"\nSaved JSON scorecard: {json_path}")
    print(f"Saved Markdown scorecard: {md_path}")

    clear_engine_caches()
    if tmp_ctx is not None:
        tmp_ctx.cleanup()

    passed = result["metrics_json"]["cases_passed"]
    total = result["metrics_json"]["total_cases"]
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
