from dagster import (
    Definitions,
    asset,
    JobDefinition,
    ScheduleDefinition,
    op,
    job,
    run_status_sensor,
    run_failure_sensor,
    DagsterRunStatus,
    RunStatusSensorContext,
    RunFailureSensorContext,
    DefaultSensorStatus,
    RetryPolicy,
    Backoff
)
import requests
import psycopg2
import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")

@asset
def dummy_asset():
    """Dummy asset to verify Dagster setup is working."""
    return [1, 2, 3]

# Fetch connections from DB
def get_db_connections():
    # Trong mạng docker network, host là postgres
    conn_str = os.getenv("PORTAL_DB_URL", "postgresql://postgres:postgres@postgres:5432/portal_db")
    connections = []
    conn = None
    cursor = None
    try:
        conn = psycopg2.connect(conn_str)
        cursor = conn.cursor()
        cursor.execute("SELECT id, db_name, schedule_interval, tenant_id, tables FROM connections")
        rows = cursor.fetchall()
        for row in rows:
            import json
            raw_tables = row[4]
            if isinstance(raw_tables, str):
                try:
                    tables_list = json.loads(raw_tables)
                except:
                    tables_list = []
            elif isinstance(raw_tables, list):
                tables_list = raw_tables
            else:
                tables_list = []

            connections.append({
                "id": row[0],
                "db_name": row[1],
                "schedule_interval": row[2],
                "tenant_id": row[3],
                "tables": tables_list
            })
    except Exception as e:
        print(f"Error reading connections from DB: {str(e)}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
    return connections

# Dynamically build jobs and schedules
jobs = []
schedules = []

try:
    connections = get_db_connections()
except Exception as e:
    print(f"Failed to fetch connections: {str(e)}")
    connections = []

def make_sync_job(conn_id, db_name):
    safe_name = db_name.replace("-", "_").replace(".", "_")
    op_name = f"sync_op_{conn_id}_{safe_name}"
    job_name = f"sync_job_{conn_id}_{safe_name}"

    @op(
        name=op_name,
        retry_policy=RetryPolicy(
            max_retries=3,
            delay=10,  # 10s delay between retries
            backoff=Backoff.EXPONENTIAL
        )
    )
    def sync_op(context):
        url = f"{BACKEND_URL}/api/connections/{conn_id}/run-sync?run_id={context.run_id}"
        context.log.info(f"Triggering sync for connection ID {conn_id} ({db_name}) at {url}")
        try:
            response = requests.post(url, timeout=600)
            if response.status_code == 200:
                result = response.json()
                context.log.info(f"Sync succeeded: {result.get('message')}")
                context.log.info(f"Load info: {result.get('load_info')}")
                return True
            else:
                err_msg = f"Sync failed with status code {response.status_code}: {response.text}"
                context.log.error(err_msg)
                raise Exception(err_msg)
        except Exception as e:
            context.log.error(f"Error calling sync API: {str(e)}")
            raise e

    @job(name=job_name)
    def sync_job():
        sync_op()

    return sync_job

for conn in connections:
    c_job = make_sync_job(conn["id"], conn["db_name"])
    jobs.append(c_job)

    cron_map = {
        "hourly": "0 * * * *",
        "daily": "0 0 * * *"
    }
    interval = conn["schedule_interval"]
    if interval in cron_map:
        safe_name = conn["db_name"].replace("-", "_").replace(".", "_")
        schedule_name = f"sync_schedule_{conn['id']}_{safe_name}"
        sched = ScheduleDefinition(
            name=schedule_name,
            job=c_job,
            cron_schedule=cron_map[interval],
            execution_timezone="Asia/Ho_Chi_Minh"
        )
        schedules.append(sched)

@run_status_sensor(run_status=DagsterRunStatus.STARTED, default_status=DefaultSensorStatus.RUNNING)
def sync_started_sensor(context: RunStatusSensorContext):
    run_id = context.dagster_run.run_id
    job_name = context.dagster_run.job_name
    if job_name.startswith("sync_job_"):
        url = f"{BACKEND_URL}/api/connections/runs/webhook"
        try:
            requests.post(url, json={
                "run_id": run_id,
                "job_name": job_name,
                "status": "started"
            }, timeout=10)
            context.log.info(f"Webhook notified backend of run start: {run_id}")
        except Exception as e:
            context.log.error(f"Error calling backend start webhook: {str(e)}")

@run_status_sensor(run_status=DagsterRunStatus.SUCCESS, default_status=DefaultSensorStatus.RUNNING)
def sync_success_sensor(context: RunStatusSensorContext):
    run_id = context.dagster_run.run_id
    job_name = context.dagster_run.job_name
    if job_name.startswith("sync_job_"):
        url = f"{BACKEND_URL}/api/connections/runs/webhook"
        try:
            requests.post(url, json={
                "run_id": run_id,
                "job_name": job_name,
                "status": "success"
            }, timeout=10)
            context.log.info(f"Webhook notified backend of run success: {run_id}")
        except Exception as e:
            context.log.error(f"Error calling backend success webhook: {str(e)}")

@run_failure_sensor(default_status=DefaultSensorStatus.RUNNING)
def sync_failure_sensor(context: RunFailureSensorContext):
    run_id = context.dagster_run.run_id
    job_name = context.dagster_run.job_name
    error_message = context.failure_event.message if context.failure_event else "Unknown error"
    if job_name.startswith("sync_job_"):
        url = f"{BACKEND_URL}/api/connections/runs/webhook"
        try:
            requests.post(url, json={
                "run_id": run_id,
                "job_name": job_name,
                "status": "failed",
                "error_message": error_message
            }, timeout=10)
            context.log.info(f"Webhook notified backend of run failure: {run_id}")
        except Exception as e:
            context.log.error(f"Error calling backend failure webhook: {str(e)}")

@op(name="iceberg_maintenance_op")
def iceberg_maintenance_op(context):
    connections = get_db_connections()
    if not connections:
        context.log.info("No connections found for Iceberg maintenance.")
        return True

    trino_url = os.getenv("TRINO_HOST", "trino")
    import trino.dbapi as trino_api

    conn = trino_api.connect(
        host=trino_url,
        port=8080,
        user="admin",
        catalog="iceberg_native"
    )
    cursor = conn.cursor()

    success_count = 0
    failure_count = 0

    try:
        for c in connections:
            tenant_id = c["tenant_id"]
            db_name = c["db_name"]
            tables = c["tables"]
            schema_name = f"tenant_{tenant_id}_{db_name}"

            for table in tables:
                table_fqn = f'"{schema_name}"."{table}"'
                context.log.info(f"Running Iceberg maintenance for table {table_fqn}...")

                # 1. Run Optimize (Compaction)
                optimize_sql = f'ALTER TABLE {table_fqn} EXECUTE optimize'
                try:
                    context.log.info(f"Executing: {optimize_sql}")
                    cursor.execute(optimize_sql)
                    cursor.fetchall()
                    context.log.info(f"SUCCESS: Optimize table {table_fqn}")
                    success_count += 1
                except Exception as e:
                    context.log.error(f"FAILED: Optimize table {table_fqn}. Error: {str(e)}")
                    failure_count += 1

                # 2. Run Expire Snapshots (Vacuum)
                expire_sql = f'ALTER TABLE {table_fqn} EXECUTE expire_snapshots(retention_threshold => \'7d\')'
                try:
                    context.log.info(f"Executing: {expire_sql}")
                    cursor.execute(expire_sql)
                    cursor.fetchall()
                    context.log.info(f"SUCCESS: Expire snapshots for table {table_fqn}")
                    success_count += 1
                except Exception as e:
                    context.log.error(f"FAILED: Expire snapshots for table {table_fqn}. Error: {str(e)}")
                    failure_count += 1

    except Exception as e:
        context.log.error(f"Error connecting or running Trino queries: {str(e)}")
        raise e
    finally:
        cursor.close()
        conn.close()

    context.log.info(f"Maintenance finished: {success_count} success, {failure_count} failed operations.")
    if failure_count > 0:
        raise Exception(f"Maintenance finished with {failure_count} failed operations.")
    return True

@job(name="iceberg_maintenance_job")
def iceberg_maintenance_job():
    iceberg_maintenance_op()

maintenance_schedule = ScheduleDefinition(
    name="iceberg_maintenance_schedule",
    job=iceberg_maintenance_job,
    cron_schedule="0 2 * * *",
    execution_timezone="Asia/Ho_Chi_Minh"
)

# New op, job and schedule for Sprint 16 SQL Alerts
@op(name="check_alerts_op")
def check_alerts_op(context):
    url = f"{BACKEND_URL}/api/alerts/check-all"
    context.log.info(f"Triggering background check for SQL alerts at {url}")
    try:
        response = requests.post(url, timeout=60)
        if response.status_code == 200:
            result = response.json()
            context.log.info(f"Alert check finished: {result.get('total_checked')} checked, {result.get('triggered_count')} triggered.")
            return True
        else:
            context.log.error(f"Alert check failed with status code {response.status_code}: {response.text}")
            return False
    except Exception as e:
        context.log.error(f"Error calling alert check API: {str(e)}")
        return False

@job(name="check_alerts_job")
def check_alerts_job():
    check_alerts_op()

check_alerts_schedule = ScheduleDefinition(
    name="check_alerts_schedule",
    job=check_alerts_job,
    cron_schedule="*/10 * * * *",
    execution_timezone="Asia/Ho_Chi_Minh"
)

defs = Definitions(
    assets=[dummy_asset],
    jobs=jobs + [iceberg_maintenance_job, check_alerts_job],
    schedules=schedules + [maintenance_schedule, check_alerts_schedule],
    sensors=[sync_started_sensor, sync_success_sensor, sync_failure_sensor]
)
