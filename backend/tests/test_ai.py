import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app

client = TestClient(app)

def test_ai_query_empty_prompt():
    response = client.post(
        "/api/ai/query",
        json={"prompt": "   "},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 400
    assert "không được để trống" in response.json()["detail"]


@patch("app.services.ai_service.AiService.get_tenant_schemas_and_tables")
def test_ai_query_no_connections(mock_get_schemas):
    # Simulate tenant has no connections
    mock_get_schemas.return_value = {}

    response = client.post(
        "/api/ai/query",
        json={"prompt": "Tính tổng doanh thu"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["sql"] == ""
    assert "Không tìm thấy nguồn dữ liệu" in res_data["explanation"]


@patch("app.services.ai_service.AiService.get_tenant_schemas_and_tables")
def test_ai_query_mock_fallback_revenue(mock_get_schemas):
    # Simulate tables for tenant_a
    mock_get_schemas.return_value = {
        "tenant_tenant_a_sales": {
            "orders": [
                {"name": "order_id", "type": "integer"},
                {"name": "amount", "type": "double"},
                {"name": "created_at", "type": "timestamp"},
                {"name": "status", "type": "varchar"}
            ]
        }
    }

    # Ask for revenue
    response = client.post(
        "/api/ai/query",
        json={"prompt": "Thống kê doanh thu theo trạng thái"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert "iceberg_native.tenant_tenant_a_sales.\"orders\"" in res_data["sql"]
    assert "SUM" in res_data["sql"]
    assert "status" in res_data["sql"]
    assert "bar" in res_data["suggested_chart"]
    assert "Demo local" in res_data["explanation"]


@patch("app.services.ai_service.AiService.get_tenant_schemas_and_tables")
def test_ai_query_mock_fallback_trend(mock_get_schemas):
    mock_get_schemas.return_value = {
        "tenant_tenant_a_sales": {
            "orders": [
                {"name": "order_id", "type": "integer"},
                {"name": "amount", "type": "double"},
                {"name": "created_at", "type": "timestamp"}
            ]
        }
    }

    # Ask for trend / day
    response = client.post(
        "/api/ai/query",
        json={"prompt": "Tăng trưởng doanh thu theo ngày"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 200
    res_data = response.json()
    assert "date_trunc" in res_data["sql"]
    assert "created_at" in res_data["sql"]
    assert "line" in res_data["suggested_chart"]


def test_ai_execute_empty_sql():
    response = client.post(
        "/api/ai/execute",
        json={"sql": "   "},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 400
    assert "không được để trống" in response.json()["detail"]


def test_ai_execute_security_missing_own_schema():
    # Attempting to run a query without referencing own schema
    response = client.post(
        "/api/ai/execute",
        json={"sql": "SELECT * FROM public.orders"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 403
    assert "phải trỏ trực tiếp tới schema doanh nghiệp" in response.json()["detail"]


def test_ai_execute_security_cross_tenant_denied():
    # Attempting to access tenant_b schema from tenant_a account while referencing tenant_a schema to bypass initial prefix check
    sql_with_leak = "SELECT * FROM iceberg_native.tenant_tenant_a_sales.orders JOIN iceberg_native.tenant_tenant_b_sales.orders ON 1=1"
    response = client.post(
        "/api/ai/execute",
        json={"sql": sql_with_leak},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 403
    assert "không có quyền truy vấn dữ liệu của tenant khác" in response.json()["detail"]


def test_ai_execute_security_dml_ddl_blocked():
    # Attempting to drop table
    response = client.post(
        "/api/ai/execute",
        json={"sql": "DROP TABLE iceberg_native.tenant_tenant_a_sales.orders"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 400
    assert "Chỉ cho phép thực hiện các câu lệnh đọc dữ liệu" in response.json()["detail"]

    # Attempting to inject drop within comment or as column name
    response = client.post(
        "/api/ai/execute",
        json={"sql": "SELECT created_at, status FROM iceberg_native.tenant_tenant_a_sales.orders; truncate table orders;"},
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 400
    assert "truncate" in response.json()["detail"].lower()
