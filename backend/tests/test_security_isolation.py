import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch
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

@patch("app.api.endpoints.connections.dlt_service.trigger_sync")
@patch("app.services.gravitino_service.create_schema_if_not_exists")
@patch("app.services.dagster_service.reload_dagster_workspace")
def test_tenant_isolation_lifecycle(mock_reload, mock_create_schema, mock_trigger, clean_db):
    mock_trigger.return_value = {"status": "success", "load_info": "mocked load"}
    mock_create_schema.return_value = True
    mock_reload.return_value = True

    # Connection payload parameters
    payload = {
        "db_type": "postgresql",
        "host": "postgres",
        "port": "5432",
        "db_name": "mock_db",
        "username": "postgres",
        "password": "postgres",
        "tables": ["users", "orders"],
        "schedule_interval": "manual"
    }

    # 1. Save connection under tenant_a
    response = client.post(
        "/api/connections/save",
        json=payload,
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response.status_code == 200
    res_data = response.json()
    conn_id = res_data["connection_id"]
    assert conn_id is not None

    # 2. Try to list connections as tenant_b (should see nothing)
    response_b = client.get(
        "/api/connections",
        headers={"X-Tenant-ID": "tenant_b"}
    )
    assert response_b.status_code == 200
    assert len(response_b.json()) == 0

    # 3. List connections as tenant_a (should see connection)
    response_a = client.get(
        "/api/connections",
        headers={"X-Tenant-ID": "tenant_a"}
    )
    assert response_a.status_code == 200
    assert len(response_a.json()) == 1
    assert response_a.json()[0]["id"] == conn_id

    # 4. Try to sync connection of tenant_a using tenant_b credentials (should return 404)
    response_sync_b = client.post(
        f"/api/connections/{conn_id}/sync",
        headers={"X-Tenant-ID": "tenant_b"}
    )
    assert response_sync_b.status_code == 404

    # 5. Try to trigger async sync of tenant_a using tenant_b credentials (should return 404)
    response_trigger_b = client.post(
        f"/api/connections/{conn_id}/trigger",
        headers={"X-Tenant-ID": "tenant_b"}
    )
    assert response_trigger_b.status_code == 404

    # 6. Verify sync_jobs isolation
    with patch("app.api.endpoints.connections.requests.post") as mock_post:
        # Mocking GraphQL returns sync jobs, some belong to conn_id (tenant_a)
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "data": {
                "pipelineRunsOrError": {
                    "results": [
                        {
                            "runId": "run-111",
                            "pipelineName": f"sync_job_{conn_id}_mock_db",
                            "status": "SUCCESS",
                            "startTime": 1234567,
                            "endTime": 1234587
                        },
                        {
                            "runId": "run-222",
                            "pipelineName": "sync_job_999_other_db",
                            "status": "SUCCESS",
                            "startTime": 1234567,
                            "endTime": 1234587
                        }
                    ]
                }
            }
        }

        # Query jobs as tenant_b (should see none because tenant_b has no allowed connection ID mapping to any run)
        jobs_b = client.get(
            "/api/connections/sync-jobs",
            headers={"X-Tenant-ID": "tenant_b"}
        )
        assert jobs_b.status_code == 200
        assert len(jobs_b.json()) == 0

        # Query jobs as tenant_a (should see run-111 because conn_id belongs to tenant_a)
        jobs_a = client.get(
            "/api/connections/sync-jobs",
            headers={"X-Tenant-ID": "tenant_a"}
        )
        assert jobs_a.status_code == 200
        assert len(jobs_a.json()) == 1
        assert jobs_a.json()[0]["run_id"] == "run-111"

    # 7. Verify sync-jobs logs isolation
    with patch("app.api.endpoints.connections.requests.post") as mock_post:
        # Mocking get logs response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "data": {
                "pipelineRunOrError": {
                    "__typename": "PipelineRun",
                    "id": "run-111",
                    "pipelineName": f"sync_job_{conn_id}_mock_db",
                    "status": "SUCCESS",
                    "eventConnection": {
                        "events": [
                            {
                                "__typename": "MessageEvent",
                                "message": "completed",
                                "timestamp": "12345678",
                                "level": "INFO"
                            }
                        ]
                    }
                }
            }
        }

        # tenant_b tries to read logs for run-111 (which belongs to tenant_a's connection)
        logs_b = client.get(
            "/api/connections/sync-jobs/run-111/logs",
            headers={"X-Tenant-ID": "tenant_b"}
        )
        assert logs_b.status_code == 403

        # tenant_a reads logs for run-111 (should succeed)
        logs_a = client.get(
            "/api/connections/sync-jobs/run-111/logs",
            headers={"X-Tenant-ID": "tenant_a"}
        )
        assert logs_a.status_code == 200
