from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.event import Event
from app.services.evaluation_service import EvaluationService
from app.views.deps import templates, get_optional_user

router = APIRouter(tags=["Jury Views"])


@router.get("/dashboard/evaluations/{assignment_id}", response_class=HTMLResponse)
def scoring_pad_page(assignment_id: int, request: Request, db: Session = Depends(get_db)):
    """Jury 8-criterion 110-mark evaluation scoring pad."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    try:
        eval_record = EvaluationService.get_evaluation_by_assignment(db, assignment_id, user)
    except HTTPException:
        return RedirectResponse(url="/dashboard", status_code=302)

    return templates.TemplateResponse(
        request=request,
        name="evaluations/scoring_pad.html",
        context={
            "user": user,
            "evaluation": eval_record,
            "assignment": eval_record.jury_assignment,
            "project": eval_record.jury_assignment.project,
            "event": eval_record.jury_assignment.event,
            "criteria": eval_record.criterion_scores,
        },
    )


@router.get("/dashboard/events/{event_id}/results", response_class=HTMLResponse)
def event_results_page(event_id: int, request: Request, db: Session = Depends(get_db)):
    """Official event evaluation results and rankings view."""
    user = get_optional_user(request, db)
    if not user or not user.is_active:
        return RedirectResponse(url="/login", status_code=302)

    event = db.query(Event).filter(Event.id == event_id).first()
    if not event:
        return RedirectResponse(url="/dashboard", status_code=302)

    try:
        results = EvaluationService.get_event_results(db, event_id, user)
    except HTTPException:
        return RedirectResponse(url="/dashboard", status_code=302)

    awards = EvaluationService.list_awards(db, event_id=event_id)

    return templates.TemplateResponse(
        request=request,
        name="evaluations/results.html",
        context={
            "user": user,
            "event": event,
            "results": results,
            "awards": awards,
        },
    )
