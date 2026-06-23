import os
from app.core.database import SessionLocal
from app.models.connection import ConnectionModel
from app.models.connection_run import ConnectionRunModel
from app.models.data_alert import DataAlertModel
from app.models.dbt_model import DbtModelModel
from app.models.feedback import FeedbackModel
from app.models.tenant_workspace import TenantWorkspaceModel

def reset_database():
    print("[Reset DB] Resetting all data tables in portal_db...")
    db = SessionLocal()
    try:
        n_runs = db.query(ConnectionRunModel).delete()
        n_alerts = db.query(DataAlertModel).delete()
        n_dbt = db.query(DbtModelModel).delete()
        n_feedback = db.query(FeedbackModel).delete()
        n_conn = db.query(ConnectionModel).delete()
        n_ws = db.query(TenantWorkspaceModel).delete()
        db.commit()
        print(f"[Reset DB] Deleted: runs={n_runs}, alerts={n_alerts}, dbt={n_dbt}, feedback={n_feedback}, conns={n_conn}, workspaces={n_ws}")
        
        # Flush Redis Cache
        try:
            from app.core.cache import get_redis_client
            redis_client = get_redis_client()
            if redis_client:
                redis_client.flushall()
                print("[Reset DB] Redis cache flushed successfully.")
        except Exception as re:
            print(f"[Reset DB] Warning: could not flush Redis: {str(re)}")

        print("[Reset DB] All tables cleared successfully.")
    except Exception as e:
        print(f"[Reset DB] Error resetting database: {str(e)}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_database()
