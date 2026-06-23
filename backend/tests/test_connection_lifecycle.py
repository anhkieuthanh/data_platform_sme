import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app
from app.core.database import SessionLocal
from app.models.connection import ConnectionModel
from app.models.connection_run import ConnectionRunModel

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    db = SessionLocal()
    try:
        db.query(ConnectionRunModel).delete()
        db.query(ConnectionModel).delete()
        db.commit()
        yield
        db.query(ConnectionRunModel).delete()
        db.query(ConnectionModel).delete()
        db.commit()
    finally:
        db.close()

@pytest.fixture
def existing_connection():
    db = SessionLocal()
    conn = ConnectionModel(
        db_type="postgresql",
        host="postgres-host",
        port="5432",
        db_name="test_db",
        username="test_user",
        password="secret_password",
        tables=["users", "orders"],
        schedule_interval="manual",
        telegram_chat_id="12345",
        tenant_id="tenant_x"
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    db.close()
    return conn.id

@patch("app.services.dagster_service.reload_dagster_workspace")
@patch("app.api.endpoints.connections.requests.post")
def test_delete_connection_without_drop(mock_post, mock_reload, existing_connection):
    mock_reload.return_value = True
    response = client.delete(
        f"/api/connections/{existing_connection}",
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # Verify connection deleted from DB
    db = SessionLocal()
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == existing_connection).first()
    assert conn is None
    db.close()

    # Reload Dagster should have been called
    mock_reload.assert_called_once()

@patch("app.services.dagster_service.reload_dagster_workspace")
@patch("app.api.endpoints.connections.delete_s3_directory")
@patch("app.api.endpoints.connections.requests.delete")
@patch("app.api.endpoints.connections.requests.post")
@patch("trino.dbapi.connect")
def test_delete_connection_with_drop(
    mock_trino_connect, mock_post, mock_delete, mock_delete_s3, mock_reload, existing_connection
):
    mock_reload.return_value = True
    mock_delete.return_value.status_code = 200

    # Mock Trino cursor to return a list of tables
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [("users",), ("orders",)]
    mock_trino_connect.return_value.cursor.return_value = mock_cursor

    # Delete connection with drop_data=True
    response = client.delete(
        f"/api/connections/{existing_connection}?drop_data=true",
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # Verify connection deleted from DB
    db = SessionLocal()
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == existing_connection).first()
    assert conn is None
    db.close()

    # Trino dropping tables & schema
    assert mock_trino_connect.called
    # S3 cleanup called
    mock_delete_s3.assert_called_once_with("lakehouse", "tenant_tenant_x_test_db/")
    # Gravitino schema deletion called
    mock_delete.assert_called_once()
    # Reload Dagster called
    mock_reload.assert_called_once()

@patch("app.services.dagster_service.reload_dagster_workspace")
@patch("app.api.endpoints.connections.trigger_dagster_sync")
@patch("app.api.endpoints.connections.dlt_service.verify_connection")
@patch("app.services.gravitino_service.create_schema_if_not_exists")
def test_edit_connection_without_password(
    mock_create_schema, mock_verify, mock_trigger, mock_reload, existing_connection
):
    mock_verify.return_value = (True, "Success")
    mock_trigger.return_value = {"status": "success", "run_id": "run-xyz"}
    mock_create_schema.return_value = True
    mock_reload.return_value = True

    # Edit request without password (empty/null)
    payload = {
        "db_type": "postgresql",
        "host": "new-host",
        "port": "5432",
        "db_name": "test_db",
        "username": "test_user",
        "password": "",  # Empty
        "tables": ["users", "orders"],
        "schedule_interval": "hourly"
    }

    response = client.put(
        f"/api/connections/{existing_connection}",
        json=payload,
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200
    assert response.json()["run_id"] == "run-xyz"

    # Check updated database record (password must remain secret_password)
    db = SessionLocal()
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == existing_connection).first()
    assert conn.host == "new-host"
    assert conn.password == "secret_password"
    assert conn.schedule_interval == "hourly"
    db.close()

@patch("app.services.dagster_service.reload_dagster_workspace")
@patch("app.api.endpoints.connections.trigger_dagster_sync")
@patch("app.api.endpoints.connections.dlt_service.verify_connection")
@patch("app.services.gravitino_service.create_schema_if_not_exists")
def test_edit_connection_with_password(
    mock_create_schema, mock_verify, mock_trigger, mock_reload, existing_connection
):
    mock_verify.return_value = (True, "Success")
    mock_trigger.return_value = {"status": "success", "run_id": "run-xyz"}
    mock_create_schema.return_value = True
    mock_reload.return_value = True

    payload = {
        "db_type": "postgresql",
        "host": "new-host",
        "port": "5432",
        "db_name": "test_db",
        "username": "test_user",
        "password": "brand_new_password",
        "tables": ["users", "orders"],
        "schedule_interval": "daily"
    }

    response = client.put(
        f"/api/connections/{existing_connection}",
        json=payload,
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200

    # Verify password was updated in DB
    db = SessionLocal()
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == existing_connection).first()
    assert conn.password == "brand_new_password"
    db.close()

@patch("app.services.dagster_service.reload_dagster_workspace")
@patch("app.api.endpoints.connections.trigger_dagster_sync")
@patch("app.api.endpoints.connections.dlt_service.verify_connection")
@patch("app.api.endpoints.connections.delete_s3_directory")
@patch("trino.dbapi.connect")
@patch("app.services.gravitino_service.create_schema_if_not_exists")
def test_edit_connection_drop_removed_tables(
    mock_create_schema, mock_trino_connect, mock_delete_s3, mock_verify, mock_trigger, mock_reload, existing_connection
):
    mock_verify.return_value = (True, "Success")
    mock_trigger.return_value = {"status": "success", "run_id": "run-xyz"}
    mock_create_schema.return_value = True
    mock_reload.return_value = True

    # Mock Trino cursor
    mock_cursor = MagicMock()
    mock_trino_connect.return_value.cursor.return_value = mock_cursor

    # Edit connection, removing the "orders" table, and setting drop_removed_tables=true
    payload = {
        "db_type": "postgresql",
        "host": "postgres-host",
        "port": "5432",
        "db_name": "test_db",
        "username": "test_user",
        "password": "",
        "tables": ["users"],  # "orders" is removed
        "schedule_interval": "manual"
    }

    response = client.put(
        f"/api/connections/{existing_connection}?drop_removed_tables=true",
        json=payload,
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200

    # Trino drop table should have been executed for "orders"
    assert mock_trino_connect.called
    mock_cursor.execute.assert_called_with('DROP TABLE IF EXISTS "orders"')
    
    # S3 directory delete should have been called for "orders" table
    mock_delete_s3.assert_called_once_with("lakehouse", "tenant_tenant_x_test_db/orders/")

@patch("app.api.endpoints.connections.dlt_service.verify_connection")
@patch("app.api.endpoints.connections.dlt_service.discover_schema")
def test_test_existing_connection(mock_discover, mock_verify, existing_connection):
    mock_verify.return_value = (True, "Success")
    mock_discover.return_value = ["users", "orders", "customers"]

    payload = {
        "db_type": "postgresql",
        "host": "postgres-host",
        "port": "5432",
        "db_name": "test_db",
        "username": "test_user",
        "password": "",  # Empty: uses existing password
        "tables": ["users"]
    }

    response = client.post(
        f"/api/connections/{existing_connection}/test",
        json=payload,
        headers={"X-Tenant-ID": "tenant_x"}
    )
    assert response.status_code == 200
    assert response.json()["tables"] == ["users", "orders", "customers"]
    mock_verify.assert_called_once_with(
        db_type="postgresql",
        host="postgres-host",
        port="5432",
        username="test_user",
        password="secret_password",  # Uses saved password
        db_name="test_db"
    )
