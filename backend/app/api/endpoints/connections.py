import os
import requests
import re
from fastapi import APIRouter, HTTPException, Depends, Request
from pydantic import BaseModel, field_validator, ValidationInfo
from typing import List, Optional
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.connection import ConnectionModel
from app.services import dlt_service
from app.core.auth import get_current_tenant
from app.core.limiter import limiter
from app.core.cache import cache_response, invalidate_cache

router = APIRouter()

# Regular expressions for validation/sanitization
HOST_REGEX = re.compile(r"^[a-zA-Z0-9.-]+$")
ALPHANUM_UNDER_DASH_REGEX = re.compile(r"^[a-zA-Z0-9_-]+$")

class ConnectionTestPayload(BaseModel):
    db_type: str
    host: str
    port: str
    db_name: str
    username: str
    password: str

    @field_validator("db_type")
    @classmethod
    def validate_db_type(cls, v: str) -> str:
        v_clean = v.strip().lower()
        if v_clean not in {"postgresql", "mysql", "google_sheets", "mongodb"}:
            raise ValueError("Unsupported database type. Supported types: postgresql, mysql, google_sheets, mongodb.")
        return v_clean

    @field_validator("host")
    @classmethod
    def validate_host(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            if "docs.google.com/spreadsheets" not in v_clean:
                raise ValueError("Google Sheets URL must be a valid docs.google.com/spreadsheets link.")
            return v_clean
        if not HOST_REGEX.match(v_clean):
            raise ValueError("Host must contain only alphanumeric characters, dots, or hyphens.")
        return v_clean

    @field_validator("port")
    @classmethod
    def validate_port(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "0"
        if not v_clean.isdigit():
            raise ValueError("Port must be a positive integer.")
        port_num = int(v_clean)
        if not (1 <= port_num <= 65535):
            raise ValueError("Port must be between 1 and 65535.")
        return str(port_num)

    @field_validator("db_name")
    @classmethod
    def validate_db_name(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "google_sheets"
        if not ALPHANUM_UNDER_DASH_REGEX.match(v_clean):
            raise ValueError("Database name must contain only alphanumeric characters, underscores, or hyphens.")
        return v_clean

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "google_sheets"
        if db_type == "mongodb" and not v_clean:
            return ""
        if not ALPHANUM_UNDER_DASH_REGEX.match(v_clean):
            raise ValueError("Username must contain only alphanumeric characters, underscores, or hyphens.")
        return v_clean

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str, info: ValidationInfo) -> str:
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v
        if db_type == "mongodb" and not v:
            return ""
        if "\x00" in v:
            raise ValueError("Password must not contain null bytes.")
        if len(v) < 1:
            raise ValueError("Password cannot be empty.")
        return v

class ConnectionSavePayload(ConnectionTestPayload):
    tables: List[str]
    schedule_interval: Optional[str] = "manual"  # 'manual', 'hourly', 'daily'
    telegram_chat_id: Optional[str] = None

    @field_validator("tables")
    @classmethod
    def validate_tables(cls, v: List[str], info: ValidationInfo) -> List[str]:
        if not v:
            raise ValueError("At least one table must be selected.")
        db_type = info.data.get("db_type")
        sanitized_tables = []
        for t in v:
            t_clean = t.strip()
            if db_type != "google_sheets":
                if not ALPHANUM_UNDER_DASH_REGEX.match(t_clean):
                    raise ValueError(f"Table name '{t}' contains invalid characters. Only alphanumeric, underscores, and hyphens are allowed.")
            sanitized_tables.append(t_clean)
        return sanitized_tables

    @field_validator("schedule_interval")
    @classmethod
    def validate_schedule_interval(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return "manual"
        v_clean = v.strip().lower()
        if v_clean not in {"manual", "hourly", "daily"}:
            raise ValueError("Unsupported schedule interval. Must be 'manual', 'hourly', or 'daily'.")
        return v_clean

class ConnectionEditPayload(BaseModel):
    db_type: str
    host: str
    port: str
    db_name: str
    username: str
    password: Optional[str] = None
    tables: List[str]
    schedule_interval: Optional[str] = "manual"
    telegram_chat_id: Optional[str] = None

    @field_validator("db_type")
    @classmethod
    def validate_db_type(cls, v: str) -> str:
        v_clean = v.strip().lower()
        if v_clean not in {"postgresql", "mysql", "google_sheets", "mongodb"}:
            raise ValueError("Unsupported database type. Supported types: postgresql, mysql, google_sheets, mongodb.")
        return v_clean

    @field_validator("host")
    @classmethod
    def validate_host(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            if "docs.google.com/spreadsheets" not in v_clean:
                raise ValueError("Google Sheets URL must be a valid docs.google.com/spreadsheets link.")
            return v_clean
        if not HOST_REGEX.match(v_clean):
            raise ValueError("Host must contain only alphanumeric characters, dots, or hyphens.")
        return v_clean

    @field_validator("port")
    @classmethod
    def validate_port(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "0"
        if not v_clean.isdigit():
            raise ValueError("Port must be a positive integer.")
        port_num = int(v_clean)
        if not (1 <= port_num <= 65535):
            raise ValueError("Port must be between 1 and 65535.")
        return str(port_num)

    @field_validator("db_name")
    @classmethod
    def validate_db_name(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "google_sheets"
        if not ALPHANUM_UNDER_DASH_REGEX.match(v_clean):
            raise ValueError("Database name must contain only alphanumeric characters, underscores, or hyphens.")
        return v_clean

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str, info: ValidationInfo) -> str:
        v_clean = v.strip()
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v_clean if v_clean else "google_sheets"
        if db_type == "mongodb" and not v_clean:
            return ""
        if not ALPHANUM_UNDER_DASH_REGEX.match(v_clean):
            raise ValueError("Username must contain only alphanumeric characters, underscores, or hyphens.")
        return v_clean

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        db_type = info.data.get("db_type")
        if db_type == "google_sheets":
            return v
        if db_type == "mongodb" and not v:
            return ""
        if "\x00" in v:
            raise ValueError("Password must not contain null bytes.")
        if len(v) < 1:
            raise ValueError("Password cannot be empty.")
        return v

    @field_validator("tables")
    @classmethod
    def validate_tables(cls, v: List[str], info: ValidationInfo) -> List[str]:
        if not v:
            raise ValueError("At least one table must be selected.")
        db_type = info.data.get("db_type")
        sanitized_tables = []
        for t in v:
            t_clean = t.strip()
            if db_type != "google_sheets":
                if not ALPHANUM_UNDER_DASH_REGEX.match(t_clean):
                    raise ValueError(f"Table name '{t}' contains invalid characters. Only alphanumeric, underscores, and hyphens are allowed.")
            sanitized_tables.append(t_clean)
        return sanitized_tables

    @field_validator("schedule_interval")
    @classmethod
    def validate_schedule_interval(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return "manual"
        v_clean = v.strip().lower()
        if v_clean not in {"manual", "hourly", "daily"}:
            raise ValueError("Unsupported schedule interval. Must be 'manual', 'hourly', or 'daily'.")
        return v_clean

def delete_s3_directory(bucket: str, prefix: str):
    from app.services.dlt_service import get_s3_client
    try:
        s3 = get_s3_client()
        paginator = s3.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=bucket, Prefix=prefix)
        delete_keys = []
        for page in pages:
            if 'Contents' in page:
                for obj in page['Contents']:
                    delete_keys.append({'Key': obj['Key']})
        if delete_keys:
            for i in range(0, len(delete_keys), 1000):
                chunk = delete_keys[i:i+1000]
                s3.delete_objects(Bucket=bucket, Delete={'Objects': chunk})
            print(f"[SeaweedFS] Deleted prefix '{prefix}' ({len(delete_keys)} objects)")
    except Exception as s3_err:
        print(f"[SeaweedFS] Error deleting prefix '{prefix}': {str(s3_err)}")

def trigger_dagster_sync(conn: ConnectionModel):
    dagster_url = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")
    url = f"{dagster_url}/graphql"
    safe_name = conn.db_name.replace("-", "_").replace(".", "_")
    job_name = f"sync_job_{conn.id}_{safe_name}"
    query = """
    mutation LaunchRunMutation($jobName: String!) {
      launchRun(executionParams: {
        selector: {
          repositoryLocationName: "repository.py",
          repositoryName: "__repository__",
          jobName: $jobName
        }
      }) {
        __typename
        ... on LaunchRunSuccess {
          run {
            runId
          }
        }
        ... on PythonError {
          message
        }
      }
    }
    """
    response = requests.post(url, json={"query": query, "variables": {"jobName": job_name}})
    if response.status_code == 200:
        result = response.json()
        if "errors" in result:
            raise Exception(f"Dagster GraphQL errors: {result['errors']}")
        data = result.get("data", {}).get("launchRun", {})
        typename = data.get("__typename")
        if typename == "LaunchRunSuccess":
            return {
                "status": "success",
                "run_id": data.get("run", {}).get("runId")
            }
        else:
            raise Exception(f"Failed to launch run: {data.get('message')}")
    else:
        raise Exception(f"Failed to communicate with Dagster: {response.text}")

@router.get("")
@limiter.limit("60/minute")
@cache_response("connections_list", ttl=60)
def list_connections(request: Request, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    # Chỉ trả về các kết nối của tenant hiện tại
    connections = db.query(ConnectionModel).filter(ConnectionModel.tenant_id == tenant_id).all()
    result = []
    for conn in connections:
        result.append({
            "id": conn.id,
            "db_type": conn.db_type,
            "host": conn.host,
            "port": conn.port,
            "db_name": conn.db_name,
            "username": conn.username,
            "tables": conn.tables,
            "schedule_interval": conn.schedule_interval,
            "telegram_chat_id": conn.telegram_chat_id,
            "created_at": conn.created_at,
            "updated_at": conn.updated_at
        })
    return result

@router.post("/test")
@limiter.limit("5/minute")
def test_connection(request: Request, payload: ConnectionTestPayload):
    success, message = dlt_service.verify_connection(
        db_type=payload.db_type,
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password=payload.password,
        db_name=payload.db_name
    )
    if not success:
        from app.services.error_parser import friendly_error_parser
        friendly_msg = friendly_error_parser(message)
        raise HTTPException(status_code=400, detail=f"Database connection failed: {friendly_msg}")
        
    try:
        tables = dlt_service.discover_schema(
            db_type=payload.db_type,
            host=payload.host,
            port=payload.port,
            username=payload.username,
            password=payload.password,
            db_name=payload.db_name
        )
        return {
            "status": "success",
            "message": "Connection verified!",
            "tables": tables
        }
    except Exception as e:
        from app.services.error_parser import friendly_error_parser
        friendly_msg = friendly_error_parser(str(e))
        raise HTTPException(status_code=400, detail=f"Database connection failed: {friendly_msg}")

@router.post("/save")
@limiter.limit("5/minute")
def save_connection(request: Request, payload: ConnectionSavePayload, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    # 1. Save connection metadata to DB under active tenant
    conn_record = db.query(ConnectionModel).filter(
        ConnectionModel.tenant_id == tenant_id,
        ConnectionModel.host == payload.host,
        ConnectionModel.port == payload.port,
        ConnectionModel.db_name == payload.db_name
    ).first()
    
    if conn_record:
        # Update existing connection
        conn_record.db_type = payload.db_type
        conn_record.username = payload.username
        conn_record.password = payload.password
        conn_record.tables = payload.tables
        conn_record.schedule_interval = payload.schedule_interval
        conn_record.telegram_chat_id = payload.telegram_chat_id
    else:
        # Create new connection
        conn_record = ConnectionModel(
            db_type=payload.db_type,
            host=payload.host,
            port=payload.port,
            db_name=payload.db_name,
            username=payload.username,
            password=payload.password,
            tables=payload.tables,
            schedule_interval=payload.schedule_interval,
            telegram_chat_id=payload.telegram_chat_id,
            tenant_id=tenant_id
        )
        db.add(conn_record)
    
    db.commit()
    db.refresh(conn_record)
    invalidate_cache("connections_list", tenant_id)

    isolated_dataset = f"tenant_{tenant_id}_{payload.db_name}"
    
    # 2. Register schema in Gravitino
    try:
        from app.services.gravitino_service import create_schema_if_not_exists
        create_schema_if_not_exists(isolated_dataset)
    except Exception as e:
        print(f"[Gravitino] Error registering schema in save_connection: {str(e)}")

    # 3. Reload Dagster workspace to apply new schedules/jobs
    try:
        from app.services.dagster_service import reload_dagster_workspace
        reload_dagster_workspace()
    except Exception as e:
        print(f"[Dagster] Error reloading workspace in save_connection: {str(e)}")

    # 4. Trigger Dagster sync asynchronously
    run_id = None
    try:
        run_info = trigger_dagster_sync(conn_record)
        run_id = run_info.get("run_id")
    except Exception as e:
        print(f"[Dagster] Error launching run in save_connection: {str(e)}")
        pass

    return {
        "status": "success",
        "message": f"Connection saved and sync run triggered asynchronously under isolated schema '{isolated_dataset}'!",
        "connection_id": conn_record.id,
        "run_id": run_id
    }

@router.post("/{connection_id}/sync")
@limiter.limit("10/minute")
def sync_connection(request: Request, connection_id: int, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Kích hoạt Dagster pipeline chạy đồng bộ bất đồng bộ (Sync Now)."""
    conn = db.query(ConnectionModel).filter(
        ConnectionModel.id == connection_id,
        ConnectionModel.tenant_id == tenant_id
    ).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found or access denied")
        
    dagster_url = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")
    url = f"{dagster_url}/graphql"
    
    safe_name = conn.db_name.replace("-", "_").replace(".", "_")
    job_name = f"sync_job_{conn.id}_{safe_name}"
    
    query = """
    mutation LaunchRunMutation($jobName: String!) {
      launchRun(executionParams: {
        selector: {
          repositoryLocationName: "repository.py",
          repositoryName: "__repository__",
          jobName: $jobName
        }
      }) {
        __typename
        ... on LaunchRunSuccess {
          run {
            runId
          }
        }
        ... on PythonError {
          message
        }
      }
    }
    """
    try:
        response = requests.post(url, json={"query": query, "variables": {"jobName": job_name}})
        if response.status_code == 200:
            result = response.json()
            if "errors" in result:
                raise HTTPException(status_code=500, detail=f"Dagster GraphQL errors: {result['errors']}")
            data = result.get("data", {}).get("launchRun", {})
            typename = data.get("__typename")
            if typename == "LaunchRunSuccess":
                invalidate_cache("sync_jobs_list", tenant_id)
                return {
                    "status": "success",
                    "message": "Pipeline run launched successfully!",
                    "run_id": data.get("run", {}).get("runId")
                }
            else:
                raise HTTPException(status_code=500, detail=f"Failed to launch run: {data.get('message')}")
        else:
            raise HTTPException(status_code=response.status_code, detail=f"Failed to communicate with Dagster: {response.text}")
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Error triggering Dagster run: {str(e)}")

@router.post("/{connection_id}/run-sync")
def run_sync_connection(connection_id: int, run_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Đồng bộ dữ liệu của connection bằng ID (đồng bộ, nội bộ gọi từ Dagster worker)."""
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")
        
    isolated_dataset = f"tenant_{conn.tenant_id}_{conn.db_name}"
    result = dlt_service.trigger_sync(
        db_type=conn.db_type,
        host=conn.host,
        port=conn.port,
        username=conn.username,
        password=conn.password,
        db_name=conn.db_name,
        tables=conn.tables,
        dataset_name=isolated_dataset
    )
    
    if result["status"] == "failed":
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {result.get('error')}")
        
    try:
        from app.services.gravitino_service import create_schema_if_not_exists
        create_schema_if_not_exists(isolated_dataset)
    except Exception as e:
        print(f"[Gravitino] Error registering schema during sync: {str(e)}")
        
    # Cập nhật số liệu thống kê vào bảng ConnectionRunModel nếu có run_id
    if run_id:
        from app.models.connection_run import ConnectionRunModel
        run_record = db.query(ConnectionRunModel).filter(ConnectionRunModel.run_id == run_id).first()
        if run_record:
            run_record.records_count = result.get("records_count", 0)
            run_record.bytes_synced = result.get("bytes_synced", 0)
            db.commit()
            print(f"[RunSync] Updated run_id {run_id} stats: {result.get('records_count')} records, {result.get('bytes_synced')} bytes.")
            
    return {
        "status": "success",
        "message": "Data ingestion sync completed!",
        "records_count": result.get("records_count", 0),
        "bytes_synced": result.get("bytes_synced", 0),
        "load_info": result.get("load_info")
    }

@router.post("/{connection_id}/trigger")
@limiter.limit("10/minute")
def trigger_connection_sync(request: Request, connection_id: int, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Kích hoạt Dagster pipeline chạy đồng bộ bất đồng bộ (Alias cho sync)."""
    return sync_connection(request, connection_id, db, tenant_id)

@router.post("/{connection_id}/test")
@limiter.limit("5/minute")
def test_existing_connection(
    request: Request,
    connection_id: int,
    payload: ConnectionEditPayload,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant)
):
    conn = db.query(ConnectionModel).filter(
        ConnectionModel.id == connection_id,
        ConnectionModel.tenant_id == tenant_id
    ).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found or access denied")

    password_to_use = payload.password
    if not password_to_use or password_to_use.strip() == "":
        password_to_use = conn.password

    success, message = dlt_service.verify_connection(
        db_type=payload.db_type,
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password=password_to_use,
        db_name=payload.db_name
    )
    if not success:
        from app.services.error_parser import friendly_error_parser
        friendly_msg = friendly_error_parser(message)
        raise HTTPException(status_code=400, detail=f"Database connection failed: {friendly_msg}")
        
    try:
        tables = dlt_service.discover_schema(
            db_type=payload.db_type,
            host=payload.host,
            port=payload.port,
            username=payload.username,
            password=password_to_use,
            db_name=payload.db_name
        )
        return {
            "status": "success",
            "message": "Connection verified!",
            "tables": tables
        }
    except Exception as e:
        from app.services.error_parser import friendly_error_parser
        friendly_msg = friendly_error_parser(str(e))
        raise HTTPException(status_code=400, detail=f"Database connection failed: {friendly_msg}")

@router.delete("/{connection_id}")
@limiter.limit("5/minute")
def delete_connection(
    request: Request,
    connection_id: int,
    drop_data: bool = False,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant)
):
    # 1. Fetch connection
    conn = db.query(ConnectionModel).filter(
        ConnectionModel.id == connection_id,
        ConnectionModel.tenant_id == tenant_id
    ).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found or access denied")

    isolated_dataset = f"tenant_{tenant_id}_{conn.db_name}"

    # 2. Cleanup Sequence if drop_data is True
    if drop_data:
        # a. Xóa Dagster Active Runs
        dagster_url = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")
        url = f"{dagster_url}/graphql"
        safe_name = conn.db_name.replace("-", "_").replace(".", "_")
        job_name = f"sync_job_{conn.id}_{safe_name}"
        
        query_runs = """
        query GetRuns($jobName: String!) {
          pipelineRunsOrError(filter: { pipelineName: $jobName }) {
            ... on PipelineRuns {
              results {
                runId
                status
              }
            }
          }
        }
        """
        try:
            res = requests.post(url, json={"query": query_runs, "variables": {"jobName": job_name}})
            if res.status_code == 200:
                runs = res.json().get("data", {}).get("pipelineRunsOrError", {}).get("results", [])
                active_statuses = {"STARTED", "RUNNING", "QUEUED", "STARTING"}
                for run in runs:
                    if run.get("status", "").upper() in active_statuses:
                        run_id_to_term = run.get("runId")
                        term_mutation = """
                        mutation Terminate($runId: String!) {
                          terminateRun(runId: $runId) {
                            __typename
                            ... on PythonError {
                              message
                            }
                          }
                        }
                        """
                        requests.post(url, json={"query": term_mutation, "variables": {"runId": run_id_to_term}})
                        print(f"[Dagster] Terminated active run: {run_id_to_term}")
        except Exception as e:
            print(f"[Dagster] Error terminating active runs: {str(e)}")

        # b. Vòng lặp DROP TABLE trên Trino & dlt State cleanup
        trino_host = os.getenv("TRINO_HOST", "trino")
        import trino.dbapi as trino_api
        try:
            trino_conn = trino_api.connect(
                host=trino_host,
                port=8080,
                user="admin",
                catalog="catalog_iceberg",
                schema=isolated_dataset
            )
            trino_cursor = trino_conn.cursor()
            trino_cursor.execute("SHOW TABLES")
            tables_in_schema = [r[0] for r in trino_cursor.fetchall()]
            for table in tables_in_schema:
                drop_sql = f'DROP TABLE IF EXISTS "{table}"'
                print(f"[Trino] Executing on delete: {drop_sql}")
                trino_cursor.execute(drop_sql)
            trino_cursor.close()
            trino_conn.close()
        except Exception as trino_err:
            print(f"[Trino] Error dropping tables in schema '{isolated_dataset}': {str(trino_err)}")

        # c. DROP SCHEMA
        try:
            trino_conn = trino_api.connect(
                host=trino_host,
                port=8080,
                user="admin",
                catalog="catalog_iceberg"
            )
            trino_cursor = trino_conn.cursor()
            drop_schema_sql = f'DROP SCHEMA IF EXISTS "{isolated_dataset}"'
            print(f"[Trino] Executing: {drop_schema_sql}")
            trino_cursor.execute(drop_schema_sql)
            trino_cursor.close()
            trino_conn.close()
        except Exception as schema_err:
            print(f"[Trino] Error dropping schema '{isolated_dataset}': {str(schema_err)}")

        # d. Gravitino schema deletion
        try:
            from app.services.gravitino_service import GRAVITINO_URL, METALAKE_NAME, CATALOG_NAME, HEADERS
            grav_url = f"{GRAVITINO_URL}/api/metalakes/{METALAKE_NAME}/catalogs/{CATALOG_NAME}/schemas/{isolated_dataset}"
            requests.delete(grav_url, headers=HEADERS)
            print(f"[Gravitino] Deleted schema '{isolated_dataset}'")
        except Exception as e:
            print(f"[Gravitino] Error deleting schema '{isolated_dataset}': {str(e)}")

        # e. Dùng boto3 quét dọn lại bucket
        from app.services.dlt_service import LAKEHOUSE_BUCKET
        delete_s3_directory(LAKEHOUSE_BUCKET, f"{isolated_dataset}/")

    # 3. Delete DB record
    db.delete(conn)
    db.commit()
    invalidate_cache("connections_list", tenant_id)
    invalidate_cache("sync_jobs_list", tenant_id)

    # 4. Reload Dagster workspace
    try:
        from app.services.dagster_service import reload_dagster_workspace
        reload_dagster_workspace()
    except Exception as e:
        print(f"[Dagster] Error reloading workspace in delete_connection: {str(e)}")

    return {
        "status": "success",
        "message": f"Connection '{conn.db_name}' deleted successfully!"
    }

@router.put("/{connection_id}")
@limiter.limit("5/minute")
def edit_connection(
    request: Request,
    connection_id: int,
    payload: ConnectionEditPayload,
    drop_removed_tables: bool = False,
    db: Session = Depends(get_db),
    tenant_id: str = Depends(get_current_tenant)
):
    # 1. Fetch connection
    conn = db.query(ConnectionModel).filter(
        ConnectionModel.id == connection_id,
        ConnectionModel.tenant_id == tenant_id
    ).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found or access denied")

    # 2. Conditional Password Handling
    password_to_use = payload.password
    if not password_to_use or password_to_use.strip() == "":
        password_to_use = conn.password

    # 3. Verification: Test Connection
    success, message = dlt_service.verify_connection(
        db_type=payload.db_type,
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password=password_to_use,
        db_name=payload.db_name
    )
    if not success:
        from app.services.error_parser import friendly_error_parser
        friendly_msg = friendly_error_parser(message)
        raise HTTPException(status_code=400, detail=f"Database connection failed: {friendly_msg}")

    isolated_dataset = f"tenant_{tenant_id}_{payload.db_name}"

    # 4. Handle removed tables drop
    if drop_removed_tables:
        old_tables = set(conn.tables or [])
        new_tables = set(payload.tables or [])
        removed_tables = old_tables - new_tables
        
        if removed_tables:
            trino_host = os.getenv("TRINO_HOST", "trino")
            import trino.dbapi as trino_api
            from app.services.dlt_service import LAKEHOUSE_BUCKET
            try:
                trino_conn = trino_api.connect(
                    host=trino_host,
                    port=8080,
                    user="admin",
                    catalog="catalog_iceberg",
                    schema=isolated_dataset
                )
                trino_cursor = trino_conn.cursor()
                for table in removed_tables:
                    clean_table_name = re.sub(r"[^a-zA-Z0-9_]", "_", table.strip().lower()).strip("_")
                    drop_sql = f'DROP TABLE IF EXISTS "{clean_table_name}"'
                    print(f"[Trino] Executing on edit: {drop_sql}")
                    trino_cursor.execute(drop_sql)
                    
                    # Delete Parquet files under SeaweedFS
                    table_prefix = f"{isolated_dataset}/{clean_table_name}/"
                    delete_s3_directory(LAKEHOUSE_BUCKET, table_prefix)
                trino_cursor.close()
                trino_conn.close()
            except Exception as trino_err:
                print(f"[Trino] Error dropping removed tables on edit: {str(trino_err)}")

    # 5. Update SQLite Record
    conn.db_type = payload.db_type
    conn.host = payload.host
    conn.port = payload.port
    conn.db_name = payload.db_name
    conn.username = payload.username
    conn.password = password_to_use
    conn.tables = payload.tables
    conn.schedule_interval = payload.schedule_interval
    conn.telegram_chat_id = payload.telegram_chat_id

    db.commit()
    db.refresh(conn)
    invalidate_cache("connections_list", tenant_id)
    invalidate_cache("sync_jobs_list", tenant_id)

    # 6. Register Schema in Gravitino
    try:
        from app.services.gravitino_service import create_schema_if_not_exists
        create_schema_if_not_exists(isolated_dataset)
    except Exception as e:
        print(f"[Gravitino] Error registering schema in edit_connection: {str(e)}")

    # 7. Reload Dagster workspace
    try:
        from app.services.dagster_service import reload_dagster_workspace
        reload_dagster_workspace()
    except Exception as e:
        print(f"[Dagster] Error reloading workspace in edit_connection: {str(e)}")

    # 8. Trigger Dagster sync asynchronously
    run_id = None
    try:
        run_info = trigger_dagster_sync(conn)
        run_id = run_info.get("run_id")
    except Exception as e:
        print(f"[Dagster] Error launching run in edit_connection: {str(e)}")

    return {
        "status": "success",
        "message": "Connection updated and sync run triggered asynchronously!",
        "connection_id": conn.id,
        "run_id": run_id
    }

@router.get("/sync-jobs")
@limiter.limit("60/minute")
@cache_response("sync_jobs_list", ttl=30)
def get_sync_jobs(request: Request, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Lấy danh sách các run từ Dagster thuộc về tenant hiện tại và gộp thống kê từ database."""
    tenant_connections = db.query(ConnectionModel).filter(ConnectionModel.tenant_id == tenant_id).all()
    allowed_conn_ids = {c.id for c in tenant_connections}

    dagster_url = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")
    url = f"{dagster_url}/graphql"
    query = """
    {
      pipelineRunsOrError(limit: 50) {
        ... on PipelineRuns {
          results {
            runId
            pipelineName
            status
            startTime
            endTime
          }
        }
      }
    }
    """
    try:
        response = requests.post(url, json={"query": query})
        if response.status_code == 200:
            result = response.json()
            if "errors" in result:
                raise HTTPException(status_code=500, detail=f"Dagster GraphQL errors: {result['errors']}")
            runs = result.get("data", {}).get("pipelineRunsOrError", {}).get("results", [])
            sync_runs = []
            for r in runs:
                name = r.get("pipelineName", "")
                if name.startswith("sync_job_"):
                    parts = name.split("_")
                    try:
                        conn_id = int(parts[2])
                    except:
                        conn_id = None
                    
                    # Chỉ trả về run nếu nó thuộc về kết nối được cấp quyền cho tenant hiện tại
                    if conn_id in allowed_conn_ids:
                        from app.models.connection_run import ConnectionRunModel
                        run_id = r.get("runId")
                        run_record = db.query(ConnectionRunModel).filter(ConnectionRunModel.run_id == run_id).first()
                        
                        records_count = run_record.records_count if run_record else None
                        bytes_synced = run_record.bytes_synced if run_record else None
                        
                        sync_runs.append({
                            "run_id": run_id,
                            "job_name": name,
                            "connection_id": conn_id,
                            "status": r.get("status").upper(),
                            "start_time": r.get("startTime"),
                            "end_time": r.get("endTime"),
                            "records_count": records_count,
                            "bytes_synced": bytes_synced
                        })
            return sync_runs
        else:
            raise HTTPException(status_code=response.status_code, detail=f"Failed to communicate with Dagster: {response.text}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error querying Dagster runs: {str(e)}")

@router.get("/sync-jobs/{run_id}/logs")
@limiter.limit("60/minute")
def get_sync_job_logs(request: Request, run_id: str, db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Lấy log chi tiết của một run từ Dagster sau khi kiểm tra quyền truy cập của tenant."""
    tenant_connections = db.query(ConnectionModel).filter(ConnectionModel.tenant_id == tenant_id).all()
    allowed_conn_ids = {c.id for c in tenant_connections}

    dagster_url = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")
    url = f"{dagster_url}/graphql"
    query = """
    query GetRunLogs($runId: ID!) {
      pipelineRunOrError(runId: $runId) {
        ... on PipelineRun {
          id
          pipelineName
          status
          eventConnection {
            events {
              __typename
              ... on MessageEvent {
                message
                timestamp
                level
              }
            }
          }
        }
        ... on PipelineRunNotFoundError {
          message
        }
      }
    }
    """
    try:
        response = requests.post(url, json={"query": query, "variables": {"runId": run_id}})
        if response.status_code == 200:
            result = response.json()
            if "errors" in result:
                raise HTTPException(status_code=500, detail=f"Dagster GraphQL errors: {result['errors']}")
            data = result.get("data", {}).get("pipelineRunOrError", {})
            typename = data.get("__typename")
            if typename == "PipelineRunNotFoundError":
                raise HTTPException(status_code=404, detail=data.get("message", "Run not found"))
            
            # Kiểm tra quyền truy cập của tenant đối với run này
            pipeline_name = data.get("pipelineName", "")
            if pipeline_name.startswith("sync_job_"):
                parts = pipeline_name.split("_")
                try:
                    conn_id = int(parts[2])
                except:
                    conn_id = None
                
                if conn_id not in allowed_conn_ids:
                    raise HTTPException(status_code=403, detail="Access denied to this run log")

            events = data.get("eventConnection", {}).get("events", [])
            log_messages = []
            for ev in events:
                msg = ev.get("message")
                level = ev.get("level")
                ts = ev.get("timestamp")
                if msg:
                    try:
                        ts_val = float(ts) / 1000.0
                    except:
                        ts_val = ts
                    log_messages.append({
                        "message": msg,
                        "level": level,
                        "timestamp": ts_val,
                        "type": ev.get("__typename")
                    })
            from app.models.connection_run import ConnectionRunModel
            run_record = db.query(ConnectionRunModel).filter(ConnectionRunModel.run_id == run_id).first()
            friendly_err = run_record.friendly_error if run_record else None

            return {
                "run_id": run_id,
                "status": data.get("status"),
                "logs": log_messages,
                "friendly_error": friendly_err
            }
        else:
            raise HTTPException(status_code=response.status_code, detail=f"Failed to communicate with Dagster: {response.text}")
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Error querying Dagster run logs: {str(e)}")

class RunWebhookPayload(BaseModel):
    run_id: str
    job_name: str
    status: str
    error_message: Optional[str] = None

@router.post("/runs/webhook")
def run_status_webhook(payload: RunWebhookPayload, db: Session = Depends(get_db)):
    """Webhook nhận thông báo trạng thái run từ Dagster."""
    if not payload.job_name.startswith("sync_job_"):
        raise HTTPException(status_code=400, detail="Invalid job name prefix")
        
    parts = payload.job_name.split("_")
    try:
        connection_id = int(parts[2])
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid connection ID in job name")
        
    conn = db.query(ConnectionModel).filter(ConnectionModel.id == connection_id).first()
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")

    from app.models.connection_run import ConnectionRunModel
    from app.services.error_parser import friendly_error_parser
    from app.services.telegram_service import send_telegram_alert
    from datetime import datetime
    
    run_record = db.query(ConnectionRunModel).filter(ConnectionRunModel.run_id == payload.run_id).first()
    if not run_record:
        run_record = ConnectionRunModel(
            connection_id=connection_id,
            run_id=payload.run_id,
            status=payload.status,
            created_at=datetime.utcnow()
        )
        db.add(run_record)
    else:
        run_record.status = payload.status
        
    if payload.status == "failed":
        run_record.error_message = payload.error_message
        friendly_err = friendly_error_parser(payload.error_message)
        run_record.friendly_error = friendly_err
        run_record.finished_at = datetime.utcnow()
        
        tenant_map = {
            "default": "SME Default Corp",
            "tenant_a": "SME Corporation A",
            "tenant_b": "SME Corporation B"
        }
        tenant_full_name = tenant_map.get(conn.tenant_id, conn.tenant_id)
        
        telegram_msg = (
            f"⚠️ <b>[CẢNH BÁO SỰ CỐ INGESTION]</b>\n\n"
            f"🏢 <b>Tenant:</b> {tenant_full_name} (ID: {conn.tenant_id})\n"
            f"🔌 <b>Nguồn kết nối:</b> {conn.db_name} ({conn.db_type.upper()})\n"
            f"🆔 <b>Run ID:</b> <code>{payload.run_id}</code>\n"
            f"❌ <b>Trạng thái:</b> THẤT BẠI (Sau 3 lần thử lại)\n\n"
            f"💡 <b>Chẩn đoán lỗi:</b>\n"
            f"<i>{friendly_err}</i>"
        )
        send_telegram_alert(telegram_msg, chat_id=conn.telegram_chat_id)
        
    elif payload.status == "success":
        run_record.finished_at = datetime.utcnow()
        db.commit()
        
        # 1. Trigger dbt transformation
        try:
            from app.services.dbt_service import DbtService
            dbt_res = DbtService.run_dbt_for_tenant(conn.tenant_id, db)
            print(f"[Webhook] Completed dbt run for tenant '{conn.tenant_id}': {dbt_res}")
        except Exception as dbt_err:
            print(f"[Webhook] Error executing dbt transformations during webhook: {str(dbt_err)}")
            
        # 2. Trigger Metabase database schema sync
        try:
            from app.services.metabase_service import MetabaseService
            db_name = f"Trino - {conn.tenant_id}"
            db_info = MetabaseService.get_database_by_name(db_name)
            if db_info:
                MetabaseService.sync_database_schema(db_info["id"])
        except Exception as mb_err:
            print(f"[Webhook] Error triggering Metabase schema sync: {str(mb_err)}")
    else:
        db.commit()
        
    db.refresh(run_record)
    invalidate_cache("sync_jobs_list", conn.tenant_id)
    return {"status": "ok", "run_id": run_record.run_id}


from app.models.feedback import FeedbackModel

class FeedbackPayload(BaseModel):
    rating: int
    comment: str
    user_email: Optional[str] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: int) -> int:
        if not (1 <= v <= 5):
            raise ValueError("Rating must be between 1 and 5 stars.")
        return v

@router.post("/feedback")
@limiter.limit("5/minute")
def submit_feedback(
    request: Request,
    payload: FeedbackPayload,
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db)
):
    from app.services.telegram_service import send_telegram_alert
    
    # Save to Database
    feedback_record = FeedbackModel(
        tenant_id=tenant_id,
        rating=payload.rating,
        comment=payload.comment,
        user_email=payload.user_email
    )
    db.add(feedback_record)
    db.commit()
    db.refresh(feedback_record)

    # Format Telegram stars rating
    stars = "⭐" * payload.rating + "☆" * (5 - payload.rating)
    
    tenant_map = {
        "default": "SME Default Corp",
        "tenant_a": "SME Corporation A",
        "tenant_b": "SME Corporation B"
    }
    tenant_full_name = tenant_map.get(tenant_id, tenant_id)

    email_str = payload.user_email if payload.user_email else "Không cung cấp"

    telegram_msg = (
        f"🔔 <b>[PHẢN HỒI MỚI TỪ KHÁCH HÀNG]</b>\n\n"
        f"🏢 <b>Tenant:</b> {tenant_full_name} (ID: {tenant_id})\n"
        f"📧 <b>Email:</b> {email_str}\n"
        f"⭐ <b>Đánh giá:</b> <b>{stars}</b> ({payload.rating}/5)\n"
        f"💬 <b>Bình luận:</b>\n"
        f"<i>\"{payload.comment}\"</i>"
    )
    
    if payload.rating <= 3:
        telegram_msg += "\n\n⚠️ <i>Lưu ý: Khách hàng đánh giá thấp, vui lòng liên hệ hỗ trợ sớm!</i>"

    send_telegram_alert(telegram_msg)

    return {
        "status": "success",
        "feedback_id": feedback_record.id,
        "message": "Feedback submitted successfully."
    }
