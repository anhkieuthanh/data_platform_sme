from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, Field
from app.core.database import get_db
from app.core.auth import get_current_tenant
from app.core.limiter import limiter
from app.models.data_alert import DataAlertModel
from app.services.alert_service import AlertService

router = APIRouter()

class AlertPayload(BaseModel):
    name: str
    sql_query: str
    threshold_condition: str = Field(pattern="^(lt|gt|eq|ne|lte|gte)$")
    threshold_value: float
    telegram_chat_id: Optional[str] = None
    is_active: bool = True

@router.get("")
@limiter.limit("30/minute")
def list_alerts(request: Request, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Retrieve all data alert rules configured for the active tenant."""
    alerts = db.query(DataAlertModel).filter(DataAlertModel.tenant_id == tenant_id).all()
    return [{
        "id": a.id,
        "name": a.name,
        "sql_query": a.sql_query,
        "threshold_condition": a.threshold_condition,
        "threshold_value": a.threshold_value,
        "telegram_chat_id": a.telegram_chat_id,
        "is_active": a.is_active,
        "last_triggered_at": a.last_triggered_at,
        "created_at": a.created_at,
        "updated_at": a.updated_at
    } for a in alerts]

@router.post("")
@limiter.limit("10/minute")
def save_alert(request: Request, payload: AlertPayload, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Create or update a data alert rule for the active tenant."""
    alert = db.query(DataAlertModel).filter(
        DataAlertModel.tenant_id == tenant_id,
        DataAlertModel.name == payload.name
    ).first()

    if alert:
        alert.sql_query = payload.sql_query
        alert.threshold_condition = payload.threshold_condition
        alert.threshold_value = payload.threshold_value
        alert.telegram_chat_id = payload.telegram_chat_id
        alert.is_active = payload.is_active
    else:
        alert = DataAlertModel(
            tenant_id=tenant_id,
            name=payload.name,
            sql_query=payload.sql_query,
            threshold_condition=payload.threshold_condition,
            threshold_value=payload.threshold_value,
            telegram_chat_id=payload.telegram_chat_id,
            is_active=payload.is_active
        )
        db.add(alert)
        
    db.commit()
    db.refresh(alert)
    return {
        "status": "success",
        "message": f"Alert rule '{payload.name}' saved successfully.",
        "alert_id": alert.id
    }

@router.delete("/{alert_id}")
@limiter.limit("10/minute")
def delete_alert(request: Request, alert_id: int, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Delete a data alert rule belonging to the active tenant."""
    alert = db.query(DataAlertModel).filter(
        DataAlertModel.id == alert_id,
        DataAlertModel.tenant_id == tenant_id
    ).first()

    if not alert:
        raise HTTPException(status_code=404, detail="Alert rule not found or access denied.")

    db.delete(alert)
    db.commit()
    return {"status": "success", "message": "Alert rule deleted successfully."}

@router.post("/{alert_id}/test")
@limiter.limit("5/minute")
def test_alert(request: Request, alert_id: int, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Manually run and evaluate an alert rule immediately for test validation."""
    alert = db.query(DataAlertModel).filter(
        DataAlertModel.id == alert_id,
        DataAlertModel.tenant_id == tenant_id
    ).first()

    if not alert:
        raise HTTPException(status_code=404, detail="Alert rule not found or access denied.")

    res = AlertService.check_alert(alert, db)
    return res

@router.post("/check-all")
def check_all_alerts(db: Session = Depends(get_db)):
    """Internal orchestration endpoint to trigger all active alerts (called by scheduler/Dagster daemon)."""
    res = AlertService.check_all_active_alerts(db)
    return res
