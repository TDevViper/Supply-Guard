from fastapi import APIRouter, HTTPException, Query

from app.db import get_session, utc_now_iso
from app.models.event_model import FeedbackRecord, FeedbackRequest

router = APIRouter()


@router.post("/feedback", response_model=FeedbackRecord, status_code=201)
def submit_feedback(req: FeedbackRequest):
    """Store user rating corrections for future evaluation and labelling."""
    if not any([req.corrected_risk, req.corrected_category, req.corrected_country, req.note.strip()]):
        raise HTTPException(status_code=422, detail="Provide at least one correction or note")

    with get_session() as conn:
        row = conn.execute(
            """
            SELECT h.id, h.title, c.risk, c.category, c.country
            FROM headlines h
            JOIN classifications c ON c.headline_id = h.id
            WHERE h.id = ?
            """,
            (req.headline_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Headline not found")

        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO feedback (
                headline_id, predicted_risk, predicted_category, predicted_country,
                corrected_risk, corrected_category, corrected_country, note, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["id"],
                row["risk"],
                row["category"],
                row["country"],
                req.corrected_risk,
                req.corrected_category,
                req.corrected_country.strip() if req.corrected_country else None,
                req.note.strip(),
                now,
            ),
        )
        return {
            "id": cur.lastrowid,
            "headline_id": row["id"],
            "title": row["title"],
            "predicted_risk": row["risk"],
            "predicted_category": row["category"],
            "predicted_country": row["country"],
            "corrected_risk": req.corrected_risk,
            "corrected_category": req.corrected_category,
            "corrected_country": req.corrected_country.strip() if req.corrected_country else None,
            "note": req.note.strip(),
            "created_at": now,
        }


@router.get("/feedback", response_model=list[FeedbackRecord])
def list_feedback(limit: int = Query(default=50, ge=1, le=200)):
    """List recent user classification corrections."""
    with get_session() as conn:
        rows = conn.execute(
            """
            SELECT f.id, f.headline_id, h.title,
                   f.predicted_risk, f.predicted_category, f.predicted_country,
                   f.corrected_risk, f.corrected_category, f.corrected_country,
                   f.note, f.created_at
            FROM feedback f
            JOIN headlines h ON h.id = f.headline_id
            ORDER BY f.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
