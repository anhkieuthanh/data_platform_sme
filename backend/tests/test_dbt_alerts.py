import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.models.dbt_model import DbtModelModel
from app.models.data_alert import DataAlertModel
from app.services.dbt_service import DbtService
from app.services.alert_service import AlertService

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    db = SessionLocal()
    try:
        db.query(DbtModelModel).delete()
        db.query(DataAlertModel).delete()
        db.commit()
    finally:
        db.close()

# ----------------- CRUD Tests -----------------

def test_dbt_model_crud():
    # 1. Create Model
    payload = {
        "name": "sales_summary",
        "sql_query": "SELECT product_id, sum(quantity) FROM orders GROUP BY 1"
    }
    res = client.post("/api/dbt/models", json=payload, headers={"X-Tenant-ID": "tenant_a"})
    assert res.status_code == 200
    assert res.json()["status"] == "success"
    model_id = res.json()["model_id"]

    # 2. List Models
    res = client.get("/api/dbt/models", headers={"X-Tenant-ID": "tenant_a"})
    assert res.status_code == 200
    models_list = res.json()
    assert len(models_list) == 1
    assert models_list[0]["name"] == "sales_summary"
    assert models_list[0]["sql_query"] == "SELECT product_id, sum(quantity) FROM orders GROUP BY 1"

    # 3. Update Model
    payload["sql_query"] = "SELECT product_id, sum(quantity) as total_qty FROM orders GROUP BY 1"
    res = client.post("/api/dbt/models", json=payload, headers={"X-Tenant-ID": "tenant_a"})
    assert res.status_code == 200

    db = SessionLocal()
    model = db.query(DbtModelModel).filter(DbtModelModel.id == model_id).first()
    assert model.sql_query == "SELECT product_id, sum(quantity) as total_qty FROM orders GROUP BY 1"
    db.close()

    # 4. Delete Model
    res = client.delete(f"/api/dbt/models/{model_id}", headers={"X-Tenant-ID": "tenant_a"})
    assert res.status_code == 200
    res = client.get("/api/dbt/models", headers={"X-Tenant-ID": "tenant_a"})
    assert len(res.json()) == 0


def test_alert_crud():
    # 1. Create Alert
    payload = {
        "name": "daily_loss",
        "sql_query": "SELECT count(*) FROM orders WHERE status = 'failed'",
        "threshold_condition": "gt",
        "threshold_value": 10.0,
        "telegram_chat_id": "123456789",
        "is_active": True
    }
    res = client.post("/api/alerts", json=payload, headers={"X-Tenant-ID": "tenant_b"})
    assert res.status_code == 200
    alert_id = res.json()["alert_id"]

    # 2. List Alerts
    res = client.get("/api/alerts", headers={"X-Tenant-ID": "tenant_b"})
    assert res.status_code == 200
    alerts_list = res.json()
    assert len(alerts_list) == 1
    assert alerts_list[0]["name"] == "daily_loss"
    assert alerts_list[0]["threshold_condition"] == "gt"
    assert alerts_list[0]["threshold_value"] == 10.0

    # 3. Delete Alert
    res = client.delete(f"/api/alerts/{alert_id}", headers={"X-Tenant-ID": "tenant_b"})
    assert res.status_code == 200


# ----------------- Service Logic Tests -----------------

@patch("subprocess.run")
@patch("app.services.dbt_service.DbtService.ensure_trino_schema")
def test_dbt_run_execution(mock_ensure_schema, mock_sub_run):
    # Add a mock model to DB
    db = SessionLocal()
    model = DbtModelModel(tenant_id="tenant_a", name="test_transform", sql_query="SELECT 1")
    db.add(model)
    db.commit()
    db.close()

    # Mock subprocess success
    mock_sub_run.return_value = MagicMock(returncode=0, stdout="dbt completed successfully", stderr="")

    # Trigger dbt run
    res = client.post("/api/dbt/run", headers={"X-Tenant-ID": "tenant_a"})
    assert res.status_code == 200
    assert res.json()["status"] == "success"
    assert "dbt completed successfully" in res.json()["stdout"]

    mock_ensure_schema.assert_called_once_with("tenant_a")
    mock_sub_run.assert_called_once()


@patch("trino.dbapi.connect")
@patch("app.services.alert_service.send_telegram_alert")
def test_alert_check_trigger(mock_send_telegram, mock_trino_conn):
    # Add a mock alert
    db = SessionLocal()
    alert = DataAlertModel(
        tenant_id="tenant_c",
        name="low_sales",
        sql_query="SELECT sum(price) FROM sales",
        threshold_condition="lt",
        threshold_value=100.0,
        telegram_chat_id="test_chat",
        is_active=True
    )
    db.add(alert)
    db.commit()
    alert_id = alert.id
    db.close()

    # Mock Trino to return a value that triggers the alert (50.0 is < 100.0)
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [[50.0]]
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_trino_conn.return_value = mock_conn

    # Trigger checking the alert
    res = client.post(f"/api/alerts/{alert_id}/test", headers={"X-Tenant-ID": "tenant_c"})
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["triggered"] is True
    assert res_data["actual_value"] == 50.0

    # Assert telegram message was triggered
    mock_send_telegram.assert_called_once()
    msg = mock_send_telegram.call_args[0][0]
    assert "low_sales" in msg
    assert "50.0" in msg
    assert "c" in msg  # tenant_id

    # Verify last_triggered_at is updated in DB
    db = SessionLocal()
    updated_alert = db.query(DataAlertModel).filter(DataAlertModel.id == alert_id).first()
    assert updated_alert.last_triggered_at is not None
    db.close()
