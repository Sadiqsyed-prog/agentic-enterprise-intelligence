"""Deterministic read-only analyzer over uploaded CSV and XLSX spreadsheets."""

import csv
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Document

logger = logging.getLogger(__name__)
_MAX_ROWS_PER_SHEET = 5000
_NUM_CLEAN_RE = re.compile(r"[\$,\s%+]")
_FINANCIAL_MEASURE_HINTS = (
    "revenue",
    "sales",
    "amount",
    "profit",
    "spend",
    "budget",
    "net",
    "gross",
    "margin",
    "income",
    "arr",
    "mrr",
)
_VOLUME_MEASURE_HINTS = (
    "total",
    "cost",
    "price",
    "units",
    "qty",
    "quantity",
    "orders",
    "count",
    "volume",
    "rating",
)


@dataclass
class TabularSheetAnalysis:
    """Computed deterministic breakdown for one CSV or Excel sheet."""

    document_id: str
    document_name: str
    sheet_name: str
    row_count: int
    headers: list[str]
    summary_text: str
    short_excerpt: str
    relevance_score: float


def _try_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    text = _NUM_CLEAN_RE.sub("", str(val).strip())
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _analyze_grid(
    *,
    headers: list[str],
    rows: list[list[Any]],
    query: str,
    document_id: str,
    document_name: str,
    sheet_name: str,
) -> TabularSheetAnalysis | None:
    if not headers or not rows:
        return None

    clean_headers = [str(h or f"col_{i}").strip() for i, h in enumerate(headers)]
    bounded_rows = rows[:_MAX_ROWS_PER_SHEET]
    row_count = len(bounded_rows)
    if row_count == 0:
        return None

    q_lower = query.lower()
    q_tokens = {t for t in re.findall(r"[a-z0-9_]+", q_lower) if len(t) >= 2}

    # Classify numeric vs categorical columns deterministically
    numeric_cols: list[int] = []
    categorical_cols: list[int] = []
    col_stats: dict[int, tuple[float, float, float]] = {}

    for col_idx, name in enumerate(clean_headers):
        col_vals = [r[col_idx] if col_idx < len(r) else "" for r in bounded_rows]
        parsed = [_try_float(v) for v in col_vals]
        valid_nums = [n for n in parsed if n is not None]
        non_empty_count = sum(1 for v in col_vals if str(v or "").strip() != "")
        is_id_col = name.lower().endswith("_id") or name.lower() == "id"

        if non_empty_count > 0 and len(valid_nums) >= 0.7 * non_empty_count and not is_id_col:
            numeric_cols.append(col_idx)
            col_stats[col_idx] = (sum(valid_nums), min(valid_nums), max(valid_nums))
        else:
            distinct = {str(v).strip() for v in col_vals if str(v or "").strip()}
            if 1 <= len(distinct) <= 30 and not is_id_col:
                categorical_cols.append(col_idx)

    if not numeric_cols and not categorical_cols:
        return None

    # Prioritize primary metric by explicit query token match first, then financial hints
    generic_verbs = {"sell", "sold", "selling", "perform", "performing", "best", "top"}
    explicit_q_tokens = q_tokens - generic_verbs

    def _metric_rank(col_idx: int) -> tuple[int, int]:
        low = clean_headers[col_idx].lower()
        col_toks = set(re.findall(r"[a-z0-9]+", low))
        q_hit = sum(1 for tok in explicit_q_tokens if tok in col_toks or tok in low)
        fin_hit = sum(3 for h in _FINANCIAL_MEASURE_HINTS if h in low)
        vol_hit = sum(1 for h in _VOLUME_MEASURE_HINTS if h in low)
        return (q_hit, fin_hit + vol_hit)

    numeric_cols.sort(key=_metric_rank, reverse=True)
    primary_num = numeric_cols[0] if numeric_cols else None

    metric_lines: list[str] = []
    for col_idx in numeric_cols[:4]:
        total_v, min_v, max_v = col_stats[col_idx]
        avg_v = total_v / max(row_count, 1)
        metric_lines.append(
            f"Metric `{clean_headers[col_idx]}`: total={total_v:,.2f}, avg={avg_v:,.2f}, "
            f"min={min_v:,.2f}, max={max_v:,.2f}."
        )

    # Group primary metric (and row counts) across categorical dimensions
    breakdown_lines: list[str] = []
    for cat_idx in categorical_cols[:3]:
        dim_name = clean_headers[cat_idx]
        grouped_sum: dict[str, float] = {}
        grouped_cnt: dict[str, int] = {}
        for row in bounded_rows:
            key = str(row[cat_idx] if cat_idx < len(row) else "").strip() or "(blank)"
            grouped_cnt[key] = grouped_cnt.get(key, 0) + 1
            if primary_num is not None:
                val = _try_float(row[primary_num] if primary_num < len(row) else None)
                grouped_sum[key] = grouped_sum.get(key, 0.0) + (val or 0.0)

        if primary_num is not None:
            ranked = sorted(grouped_sum.items(), key=lambda x: x[1], reverse=True)
            grand = sum(abs(v) for _, v in ranked) or 1.0
            top_str = "; ".join(
                f"{k}={v:,.2f} ({(v / grand) * 100:.1f}%, {grouped_cnt[k]} rows)"
                for k, v in ranked[:6]
            )
            breakdown_lines.append(
                f"Breakdown of `{clean_headers[primary_num]}` by `{dim_name}`: {top_str}."
            )
        else:
            ranked_c = sorted(grouped_cnt.items(), key=lambda x: x[1], reverse=True)
            breakdown_lines.append(
                f"Row distribution by `{dim_name}`: "
                + "; ".join(f"{k}={c} rows" for k, c in ranked_c[:6])
                + "."
            )

    lines: list[str] = [
        f"Spreadsheet `{document_name}` (sheet `{sheet_name}`, {row_count} data row(s)).",
        f"Columns: {', '.join(clean_headers)}.",
        *breakdown_lines,
        *metric_lines,
    ]

    full_summary = "\n".join(lines)
    header_tokens = {t for h in clean_headers for t in re.findall(r"[a-z0-9_]+", h.lower())}
    name_tokens = set(re.findall(r"[a-z0-9_]+", f"{document_name} {sheet_name}".lower()))
    overlap = len(q_tokens & (header_tokens | name_tokens))
    relevance = 1.0 + overlap * 0.5 + (0.2 if numeric_cols else 0.0)

    short_preview = " | ".join(lines[1:4])[:280]
    if len(" | ".join(lines[1:4])) > 280:
        short_preview += "..."

    return TabularSheetAnalysis(
        document_id=document_id,
        document_name=document_name,
        sheet_name=sheet_name,
        row_count=row_count,
        headers=clean_headers,
        summary_text=full_summary,
        short_excerpt=short_preview,
        relevance_score=relevance,
    )


def analyze_uploaded_spreadsheets(
    db: Session,
    *,
    query: str,
    document_ids: list[str] | None = None,
    max_sheets: int = 3,
) -> list[TabularSheetAnalysis]:
    """Perform exact read-only aggregations over ready CSV/XLSX files in the Knowledge Vault."""
    stmt = (
        select(Document)
        .where(Document.status == "ready")
        .where(Document.file_ext.in_([".csv", ".xlsx"]))
        .order_by(Document.created_at.desc())
    )
    if document_ids:
        stmt = stmt.where(Document.id.in_(document_ids))

    docs = list(db.scalars(stmt).all())
    analyses: list[TabularSheetAnalysis] = []

    for doc in docs:
        path = Path(doc.storage_path)
        if not path.exists():
            continue

        if doc.file_ext.lower() == ".csv":
            try:
                raw_text = path.read_bytes().decode("utf-8-sig", errors="replace")
                parsed_rows = list(csv.reader(raw_text.splitlines()))
                if len(parsed_rows) >= 2:
                    item = _analyze_grid(
                        headers=parsed_rows[0],
                        rows=[list(r) for r in parsed_rows[1:] if any(str(c).strip() for c in r)],
                        query=query,
                        document_id=doc.id,
                        document_name=doc.filename,
                        sheet_name="csv",
                    )
                    if item:
                        analyses.append(item)
            except Exception as exc:
                logger.warning("Tabular CSV analysis skipped for %s: %s", doc.filename, exc)
                continue
        elif doc.file_ext.lower() == ".xlsx":
            wb = None
            try:
                wb = load_workbook(filename=str(path), read_only=True, data_only=True)
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    all_rows = [
                        ["" if cell is None else cell for cell in row]
                        for row in ws.iter_rows(values_only=True, max_row=_MAX_ROWS_PER_SHEET + 1)
                    ]
                    non_empty = [r for r in all_rows if any(str(c or "").strip() for c in r)]
                    if len(non_empty) >= 2:
                        item = _analyze_grid(
                            headers=[str(c or "") for c in non_empty[0]],
                            rows=non_empty[1:],
                            query=query,
                            document_id=doc.id,
                            document_name=doc.filename,
                            sheet_name=sheet_name,
                        )
                        if item:
                            analyses.append(item)
            except Exception as exc:
                logger.warning("Tabular XLSX analysis skipped for %s: %s", doc.filename, exc)
                continue
            finally:
                if wb is not None:
                    wb.close()

    analyses.sort(key=lambda a: a.relevance_score, reverse=True)
    return analyses[:max_sheets]
