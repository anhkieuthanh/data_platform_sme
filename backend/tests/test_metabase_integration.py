import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
from app.main import app
from app.core.database import SessionLocal
from app.models.connection import ConnectionModel

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    db = SessionLocal()
    try:
        db.query(ConnectionModel).delete()
        db.commit()
        yield
        db.query(ConnectionModel).delete()
        db.commit()
    finally:
        db.close()

def test_embed_url_no_connection(clean_db):
    """Kiểm tra khi tenant chưa cấu hình connection nào."""
    response = client.get(
        "/api/analytics/embed-url",
        headers={"X-Tenant-ID": "tenant_test_empty"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "no_connection"
    assert "Vui lòng thiết lập kết nối dữ liệu" in res_data["message"]

@patch("app.api.endpoints.analytics.MetabaseService.get_tenant_embed_url")
def test_embed_url_success(mock_get_url, clean_db):
    """Kiểm tra khi tenant đã có connection và sinh URL thành công."""
    mock_get_url.return_value = "http://localhost:3001/embed/dashboard/mocked-token-123#bordered=true"

    # Setup connection record
    db = SessionLocal()
    try:
        conn = ConnectionModel(
            db_type="google_sheets",
            host="https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
            port="",
            db_name="my_sheets",
            username="",
            password="",
            tables=["Sheet1"],
            schedule_interval="manual",
            tenant_id="tenant_test_success"
        )
        db.add(conn)
        db.commit()
    finally:
        db.close()

    response = client.get(
        "/api/analytics/embed-url",
        headers={"X-Tenant-ID": "tenant_test_success"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["embed_url"] == "http://localhost:3001/embed/dashboard/mocked-token-123#bordered=true"

@patch("app.api.endpoints.analytics.MetabaseService.get_tenant_embed_url")
def test_embed_url_fallback_on_error(mock_get_url, clean_db):
    """Kiểm tra cơ chế fallback về Mock Dashboard khi Metabase gặp sự cố."""
    mock_get_url.side_effect = Exception("Metabase connection refused")

    # Setup connection record
    db = SessionLocal()
    try:
        conn = ConnectionModel(
            db_type="google_sheets",
            host="https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
            port="",
            db_name="my_sheets",
            username="",
            password="",
            tables=["Sheet1"],
            schedule_interval="manual",
            tenant_id="tenant_test_fallback"
        )
        db.add(conn)
        db.commit()
    finally:
        db.close()

    response = client.get(
        "/api/analytics/embed-url",
        headers={"X-Tenant-ID": "tenant_test_fallback"}
    )
    assert response.status_code == 200
    res_data = response.json()
    # Phải trả về trạng thái fallback cùng URL nhúng giả lập
    assert res_data["status"] == "fallback"
    assert "mock-metabase/dashboard" in res_data["embed_url"]
