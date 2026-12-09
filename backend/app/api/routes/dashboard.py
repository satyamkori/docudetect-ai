from collections import defaultdict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.documents import _to_summary
from app.api.routes.health import models_status
from app.db.models import Document, User
from app.db.session import get_db
from app.schemas.analysis import DashboardStatsOut
from app.services.pipeline_orchestrator import purge_expired_documents

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardStatsOut)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    purge_expired_documents(db)
    docs = (
        db.query(Document)
        .filter(Document.owner_id == current_user.id)
        .order_by(Document.created_at.desc())
        .all()
    )

    text_breakdown = {
        "human_associated": 0,
        "mixed_or_uncertain": 0,
        "ai_associated": 0,
        "unscored_model_unavailable": 0,
        "no_text_extracted": 0,
    }
    image_breakdown = {
        "real_associated": 0,
        "uncertain": 0,
        "synthetic_associated": 0,
        "unscored_model_unavailable": 0,
    }

    daily_map = defaultdict(lambda: {"date": "", "documents": 0, "ai_associated": 0, "mixed_or_uncertain": 0, "human_associated": 0, "unscored": 0})

    completed_count = 0
    for doc in docs:
        day_key = doc.created_at.strftime("%Y-%m-%d")
        daily_map[day_key]["date"] = day_key
        daily_map[day_key]["documents"] += 1

        if doc.status == "completed" and doc.analysis_run:
            completed_count += 1
            run = doc.analysis_run
            lbl = run.text_overall_label
            text_breakdown[lbl] = text_breakdown.get(lbl, 0) + 1

            if lbl in ("ai_associated", "mixed_or_uncertain", "human_associated"):
                daily_map[day_key][lbl] += 1
            else:
                daily_map[day_key]["unscored"] += 1

            for img in run.images:
                image_breakdown[img.classification] = image_breakdown.get(img.classification, 0) + 1

    trends = [daily_map[k] for k in sorted(daily_map.keys())][-14:]

    return DashboardStatsOut(
        total_documents=len(docs),
        completed_documents=completed_count,
        text_breakdown=text_breakdown,
        image_breakdown=image_breakdown,
        recent_documents=[_to_summary(d) for d in docs[:6]],
        trends=trends,
        models_status=models_status(),
    )
