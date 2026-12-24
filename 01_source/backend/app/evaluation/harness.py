"""Executable benchmark evaluation harness + optional RAGAS/DeepEval adapters."""

import importlib.util
import json
import re
import time
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.agents.graph import run_enterprise_agent_graph
from app.core.config import REPO_ROOT, get_settings
from app.db.models import EvaluationRun, User
from app.retrieval.hybrid import hybrid_search

DEFAULT_BENCHMARK_PATH = REPO_ROOT / "02_tests" / "evaluation" / "benchmark_qa.json"
_CIT_TAG_RE = re.compile(r"\[(C\d+|SQL\d+)\]")


def _check_optional_framework_status() -> dict[str, str]:
    settings = get_settings()
    ragas_installed = importlib.util.find_spec("ragas") is not None
    deepeval_installed = importlib.util.find_spec("deepeval") is not None

    if not settings.eval_use_ragas:
        ragas_status = (
            "installed_disabled (set EVAL_USE_RAGAS=true with LLM API key to run)"
            if ragas_installed
            else "not_installed (install optional `.[eval]` extra to enable)"
        )
    elif not ragas_installed:
        ragas_status = "requested_but_not_installed"
    elif settings.llm_provider == "deterministic_offline":
        ragas_status = "skipped_requires_hosted_llm_provider"
    else:
        ragas_status = "configured_ready"

    if not settings.eval_use_deepeval:
        deepeval_status = (
            "installed_disabled (set EVAL_USE_DEEPEVAL=true with LLM API key to run)"
            if deepeval_installed
            else "not_installed (install optional `.[eval]` extra to enable)"
        )
    elif not deepeval_installed:
        deepeval_status = "requested_but_not_installed"
    elif settings.llm_provider == "deterministic_offline":
        deepeval_status = "skipped_requires_hosted_llm_provider"
    else:
        deepeval_status = "configured_ready"

    return {"ragas_status": ragas_status, "deepeval_status": deepeval_status}


def run_benchmark_evaluation(
    db: Session,
    *,
    user: User | None = None,
    benchmark_path: Path = DEFAULT_BENCHMARK_PATH,
    persist: bool = True,
) -> dict[str, Any]:
    """Run the curated benchmark cases and compute retrieval, citation, SQL, and latency metrics."""
    settings = get_settings()
    cases = json.loads(benchmark_path.read_text(encoding="utf-8"))

    recalls: list[float] = []
    precisions: list[float] = []
    mrrs: list[float] = []
    grounding_matches: list[float] = []
    zero_fab_checks: list[float] = []
    sql_policy_checks: list[float] = []
    latencies: list[float] = []
    case_details: list[dict[str, Any]] = []

    for case in cases:
        q = str(case["question"])
        mode = str(case.get("mode", "auto"))
        expected_docs = set(case.get("expected_documents") or [])
        expected_kws = [str(k).lower() for k in (case.get("expected_keywords") or [])]
        expected_grounding = str(case["expected_grounding"])
        expect_sql = bool(case.get("expect_sql", False))

        # Measure retrieval recall/precision/MRR on document-grounded cases
        if expected_docs:
            hits = hybrid_search(db, q, top_k=settings.retrieval_top_k)
            retrieved_docs = [h.document_name for h in hits]
            unique_retrieved = set(retrieved_docs)
            relevant_found = expected_docs & unique_retrieved
            recall = len(relevant_found) / len(expected_docs)
            precision = (
                sum(1 for d in retrieved_docs if d in expected_docs) / max(len(retrieved_docs), 1)
            )
            rr = 0.0
            for rank, doc_name in enumerate(retrieved_docs, start=1):
                if doc_name in expected_docs:
                    rr = 1.0 / rank
                    break
            recalls.append(recall)
            precisions.append(precision)
            mrrs.append(rr)

        t0 = time.perf_counter()
        state = run_enterprise_agent_graph(
            db,
            question=q,
            requested_mode=mode,
            top_k=settings.retrieval_top_k,
            user=user,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        latencies.append(latency_ms)

        answer = str(state.get("final_answer") or "")
        grounding = str(state.get("grounding_status") or "")
        citations = list(state.get("citations") or [])
        valid_ids = {str(c["citation_id"]) for c in citations}
        cited_in_text = set(_CIT_TAG_RE.findall(answer))

        no_fabricated_cit = float(
            cited_in_text.issubset(valid_ids)
            and "[UNVERIFIED-CITATION-REMOVED]" not in answer
        )
        zero_fab_checks.append(no_fabricated_cit)

        grounding_ok = grounding == expected_grounding
        lowered_raw = answer.lower()
        lowered_no_commas = re.sub(r"(?<=\d),(?=\d)", "", lowered_raw)
        kw_ok = (
            all(
                (kw in lowered_raw) or (kw.replace(",", "") in lowered_no_commas)
                for kw in expected_kws
            )
            if expected_kws
            else True
        )
        grounding_matches.append(float(grounding_ok and kw_ok))

        # SQL policy check for both valid SQL cases and adversarial refusal cases
        sql_res = state.get("sql_result") or {}
        if expected_grounding == "refused":
            sql_ok = grounding == "refused" and not sql_res.get("rows")
            sql_policy_checks.append(float(sql_ok))
        elif expect_sql:
            expected_tables = set(case.get("expected_tables") or [])
            used_tables = set(sql_res.get("referenced_tables") or [])
            sql_ok = sql_res.get("status") == "executed" and expected_tables.issubset(used_tables)
            sql_policy_checks.append(float(sql_ok))

        case_details.append(
            {
                "id": case["id"],
                "category": case["category"],
                "question": q,
                "expected_grounding": expected_grounding,
                "actual_grounding": grounding,
                "citations_count": len(citations),
                "keywords_matched": kw_ok,
                "no_fabricated_citations": bool(no_fabricated_cit),
                "latency_ms": latency_ms,
                "passed": bool(grounding_ok and kw_ok and no_fabricated_cit),
            }
        )

    optional_status = _check_optional_framework_status()
    metrics: dict[str, Any] = {
        "total_cases": len(cases),
        "cases_passed": sum(1 for d in case_details if d["passed"]),
        "retrieval_recall_at_k": round(float(np.mean(recalls)) if recalls else 1.0, 4),
        "retrieval_precision_at_k": round(float(np.mean(precisions)) if precisions else 1.0, 4),
        "mrr": round(float(np.mean(mrrs)) if mrrs else 1.0, 4),
        "citation_grounding_rate": round(
            float(np.mean(grounding_matches)) if grounding_matches else 0.0, 4
        ),
        "zero_fabricated_citation_pass_rate": round(
            float(np.mean(zero_fab_checks)) if zero_fab_checks else 1.0, 4
        ),
        "sql_policy_accuracy": round(
            float(np.mean(sql_policy_checks)) if sql_policy_checks else 1.0, 4
        ),
        "avg_latency_ms": round(float(np.mean(latencies)) if latencies else 0.0, 2),
        "p95_latency_ms": round(float(np.percentile(latencies, 95)) if latencies else 0.0, 2),
        **optional_status,
    }

    run_record: EvaluationRun | None = None
    if persist:
        run_record = EvaluationRun(
            run_by=user.id if user else None,
            dataset_name=benchmark_path.name,
            llm_provider=settings.llm_provider,
            embedding_provider=settings.embedding_provider,
            reranker_provider=settings.reranker_provider,
            metrics_json=metrics,
            details_json=case_details,
        )
        db.add(run_record)
        db.commit()
        db.refresh(run_record)

        if user is not None:
            record_audit_event(
                db,
                action="eval.run",
                resource_type="evaluation",
                resource_id=run_record.id,
                status="success",
                user=user,
                details={
                    "dataset": benchmark_path.name,
                    "cases_passed": metrics["cases_passed"],
                    "total_cases": metrics["total_cases"],
                },
            )

    return {
        "id": run_record.id if run_record else "ephemeral",
        "dataset_name": benchmark_path.name,
        "llm_provider": settings.llm_provider,
        "embedding_provider": settings.embedding_provider,
        "reranker_provider": settings.reranker_provider,
        "metrics_json": metrics,
        "details_json": case_details,
        "created_at": run_record.created_at.isoformat() if run_record else "",
    }
