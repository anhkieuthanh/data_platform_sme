import os
import shutil
import subprocess
from typing import List, Dict, Any
import trino.dbapi as trino_api
from sqlalchemy.orm import Session
from app.models.dbt_model import DbtModelModel

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))

class DbtService:
    @staticmethod
    def ensure_trino_schema(tenant_id: str):
        """Ensure that the target analytics schema exists in Trino before running dbt."""
        schema_name = f"tenant_{tenant_id}_analytics"
        print(f"[dbt-Service] Ensuring Trino schema 'catalog_iceberg.{schema_name}' exists...")
        conn = None
        cursor = None
        try:
            conn = trino_api.connect(
                host=TRINO_HOST,
                port=TRINO_PORT,
                user="admin",
                catalog="catalog_iceberg"
            )
            cursor = conn.cursor()
            cursor.execute(f"CREATE SCHEMA IF NOT EXISTS catalog_iceberg.{schema_name}")
            cursor.fetchall()
            print(f"[dbt-Service] Schema 'catalog_iceberg.{schema_name}' is ready.")
        except Exception as e:
            print(f"[dbt-Service] Error ensuring schema: {str(e)}")
            raise e
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    @staticmethod
    def run_dbt_for_tenant(tenant_id: str, db: Session, model_name: str = None) -> Dict[str, Any]:
        """Dynamically generates a dbt project for a tenant and executes 'dbt run'."""
        # 1. Fetch all models for the tenant
        models = db.query(DbtModelModel).filter(DbtModelModel.tenant_id == tenant_id).all()
        if not models:
            return {
                "status": "skipped",
                "message": "No dbt models defined for this tenant. Skipping dbt execution."
            }

        # 2. Ensure schema exists in Trino
        try:
            DbtService.ensure_trino_schema(tenant_id)
        except Exception as e:
            return {
                "status": "failed",
                "error": f"Failed to verify or create target schema: {str(e)}"
            }

        # 3. Create run directory
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        run_dir = os.path.join(base_dir, "dbt_runs", f"tenant_{tenant_id}")
        models_dir = os.path.join(run_dir, "models")
        
        os.makedirs(models_dir, exist_ok=True)

        # 4. Generate dbt_project.yml
        project_yml = f"""name: 'data_platform_dbt'
version: '1.0.0'
config-version: 2
profile: 'default'
model-paths: ["models"]
target-path: "target"
clean-targets:
  - "target"
models:
  data_platform_dbt:
    +materialized: ephemeral
"""
        with open(os.path.join(run_dir, "dbt_project.yml"), "w") as f:
            f.write(project_yml)

        # 5. Generate profiles.yml
        schema_name = f"tenant_{tenant_id}_analytics"
        profiles_yml = f"""default:
  outputs:
    prod:
      type: trino
      method: none
      user: admin
      password: ""
      host: {TRINO_HOST}
      port: {TRINO_PORT}
      catalog: catalog_iceberg
      schema: {schema_name}
      threads: 4
      http_scheme: http
  target: prod
"""
        with open(os.path.join(run_dir, "profiles.yml"), "w") as f:
            f.write(profiles_yml)

        # 6. Write SQL model files
        # We clean old SQL files first
        for item in os.listdir(models_dir):
            if item.endswith(".sql"):
                os.remove(os.path.join(models_dir, item))

        for model in models:
            filename = f"{model.name}.sql"
            with open(os.path.join(models_dir, filename), "w") as f:
                f.write(model.sql_query)

        # 7. Execute dbt run via subprocess
        print(f"[dbt-Service] Running 'dbt run' for tenant '{tenant_id}'" + (f" (select model: {model_name})" if model_name else "") + "...")
        try:
            # We run it using the local project-dir and profiles-dir pointing to our temp folder
            cmd = [
                "dbt", "run",
                "--project-dir", run_dir,
                "--profiles-dir", run_dir
            ]
            if model_name:
                cmd.extend(["--select", model_name])
            
            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=180
            )

            stdout = result.stdout
            stderr = result.stderr

            if result.returncode == 0:
                print(f"[dbt-Service] dbt execution succeeded for tenant '{tenant_id}'!")
                return {
                    "status": "success",
                    "stdout": stdout,
                    "stderr": stderr
                }
            else:
                print(f"[dbt-Service] dbt execution failed for tenant '{tenant_id}' with returncode {result.returncode}.")
                return {
                    "status": "failed",
                    "error": "dbt run failed.",
                    "stdout": stdout,
                    "stderr": stderr
                }
        except subprocess.TimeoutExpired:
            return {
                "status": "failed",
                "error": "dbt run timed out."
            }
        except Exception as ex:
            return {
                "status": "failed",
                "error": f"Internal subprocess exception: {str(ex)}"
            }
