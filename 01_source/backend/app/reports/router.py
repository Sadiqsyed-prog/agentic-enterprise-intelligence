"""Report export routes (/api/v1/reports/export)."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.admin.audit import record_audit_event
from app.auth.dependencies import get_current_user
from app.db.models import ChatMessage, ChatSession, User
from app.db.session import get_db
from app.reports.schemas import ReportExportRequest
from app.reports.service import build_csv_bytes, build_pdf_bytes

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/export")
def export_report(
    payload: ReportExportRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Export a grounded chat answer or analytics table as PDF or CSV."""
    question = payload.question
    answer = payload.answer
    grounding_status = payload.grounding_status
    citations = payload.citations
    columns = payload.columns
    rows = payload.rows
    generated_sql = payload.generated_sql

    if payload.message_id:
        msg = db.get(ChatMessage, payload.message_id)
        if not msg:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Chat message not found."
            )
        session = db.get(ChatSession, msg.session_id)
        if not session or (session.user_id != user.id and user.role != "admin"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this message."
            )
        answer = answer or msg.content
        grounding_status = grounding_status or msg.grounding_status
        citations = citations or list(msg.citations_json or [])
        if msg.sql_result_json:
            columns = columns or list(msg.sql_result_json.get("columns") or [])
            rows = rows or list(msg.sql_result_json.get("rows") or [])
            generated_sql = generated_sql or msg.sql_result_json.get("generated_sql")
        if not question:
            question = session.title

    if payload.format == "csv":
        content = build_csv_bytes(
            title=payload.title,
            question=question,
            grounding_status=grounding_status,
            answer=answer,
            citations=citations,
            columns=columns,
            rows=rows,
        )
        media_type = "text/csv; charset=utf-8"
        filename = "enterprise_intelligence_report.csv"
    else:
        content = build_pdf_bytes(
            title=payload.title,
            question=question,
            grounding_status=grounding_status,
            answer=answer,
            citations=citations,
            columns=columns,
            rows=rows,
            generated_sql=generated_sql,
        )
        media_type = "application/pdf"
        filename = "enterprise_intelligence_report.pdf"

    record_audit_event(
        db,
        action="report.export",
        resource_type="report",
        resource_id=payload.message_id,
        status="success",
        user=user,
        details={"format": payload.format, "row_count": len(rows), "citations": len(citations)},
        request=request,
    )

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
