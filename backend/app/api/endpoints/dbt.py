from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from app.core.database import get_db
from app.core.auth import get_current_tenant
from app.core.limiter import limiter
from app.models.dbt_model import DbtModelModel
from app.services.dbt_service import DbtService

router = APIRouter()

class DbtModelPayload(BaseModel):
    name: str
    sql_query: str

@router.get("/models")
@limiter.limit("30/minute")
def list_dbt_models(request: Request, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Retrieve all dbt transformation models belonging to the active tenant."""
    models = db.query(DbtModelModel).filter(DbtModelModel.tenant_id == tenant_id).all()
    return [{
        "id": m.id,
        "name": m.name,
        "sql_query": m.sql_query,
        "created_at": m.created_at,
        "updated_at": m.updated_at
    } for m in models]

@router.post("/models")
@limiter.limit("10/minute")
def save_dbt_model(request: Request, payload: DbtModelPayload, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Save or update a dbt model SQL query for the active tenant."""
    # Ensure model name is alphanumeric + underscore
    import re
    if not re.match(r"^[a-zA-Z0-9_]+$", payload.name):
        raise HTTPException(status_code=400, detail="Model name must contain only alphanumeric characters or underscores.")

    model = db.query(DbtModelModel).filter(
        DbtModelModel.tenant_id == tenant_id,
        DbtModelModel.name == payload.name
    ).first()

    if model:
        model.sql_query = payload.sql_query
    else:
        model = DbtModelModel(
            tenant_id=tenant_id,
            name=payload.name,
            sql_query=payload.sql_query
        )
        db.add(model)
        
    db.commit()
    db.refresh(model)
    return {
        "status": "success",
        "message": f"dbt model '{payload.name}' saved successfully.",
        "model_id": model.id
    }

@router.delete("/models/{model_id}")
@limiter.limit("10/minute")
def delete_dbt_model(request: Request, model_id: int, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Delete a dbt model belonging to the active tenant."""
    model = db.query(DbtModelModel).filter(
        DbtModelModel.id == model_id,
        DbtModelModel.tenant_id == tenant_id
    ).first()

    if not model:
        raise HTTPException(status_code=404, detail="dbt model not found or access denied.")

    db.delete(model)
    db.commit()
    return {"status": "success", "message": "dbt model deleted successfully."}

@router.post("/run")
@limiter.limit("5/minute")
def run_dbt(request: Request, model_name: Optional[str] = None, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Manually compile and execute dbt run transformations for the active tenant (optionally for a specific model)."""
    try:
        res = DbtService.run_dbt_for_tenant(tenant_id, db, model_name=model_name)
        if res["status"] == "failed":
            raise HTTPException(status_code=500, detail=res)
        return res
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to run dbt: {str(e)}")
