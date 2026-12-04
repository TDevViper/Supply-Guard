from fastapi import APIRouter, HTTPException, Query

from app.models.event_model import (
    AlertEvalResult,
    AlertHistoryOut,
    AlertRuleCreate,
    AlertRuleOut,
    AlertRuleUpdate,
)
from app.services import alert_service

router = APIRouter()


@router.get("/alerts/rules", response_model=list[AlertRuleOut])
def get_alert_rules():
    return alert_service.list_rules()


@router.post("/alerts/rules", response_model=AlertRuleOut, status_code=201)
def create_alert_rule(req: AlertRuleCreate):
    try:
        return alert_service.create_rule(
            name=req.name,
            region=req.region,
            supplier_id=req.supplier_id,
            min_risk=req.min_risk,
            category=req.category,
            channel=req.channel,
            cooldown_minutes=req.cooldown_minutes,
            digest_mode=req.digest_mode,
        )
    except alert_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.patch("/alerts/rules/{rule_id}", response_model=AlertRuleOut)
def patch_alert_rule(rule_id: int, req: AlertRuleUpdate):
    try:
        return alert_service.update_rule(
            rule_id,
            enabled=req.enabled,
            cooldown_minutes=req.cooldown_minutes,
            digest_mode=req.digest_mode,
        )
    except alert_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/alerts/rules/{rule_id}", status_code=204)
def remove_alert_rule(rule_id: int):
    try:
        alert_service.delete_rule(rule_id)
    except alert_service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/alerts/history", response_model=list[AlertHistoryOut])
def get_alert_history(limit: int = Query(default=100, ge=1, le=500)):
    return alert_service.list_history(limit=limit)


@router.post("/alerts/evaluate", response_model=AlertEvalResult)
def trigger_alert_evaluation():
    return alert_service.evaluate_alerts()


@router.post("/alerts/digest")
def send_digest():
    return {"processed": alert_service.flush_digest()}
