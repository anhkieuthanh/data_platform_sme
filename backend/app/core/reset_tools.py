import os
import requests
import trino.dbapi as trino_api
from app.services.dlt_service import get_s3_client, LAKEHOUSE_BUCKET
from app.services.dagster_service import reload_dagster_workspace

def reset_all_tools():
    print("[Reset Tools] Starting full cleanup of Lakehouse tools (Trino, S3, Gravitino, Dagster)...")
    
    # 1. Clean Trino and Gravitino schemas
    trino_host = os.getenv("TRINO_HOST", "trino")
    GRAVITINO_URL = os.getenv("GRAVITINO_URL", "http://gravitino:8090")
    METALAKE_NAME = os.getenv("GRAVITINO_METALAKE", "demo_metalake")
    CATALOG_NAME = os.getenv("GRAVITINO_CATALOG", "catalog_iceberg")
    headers = {
        "Accept": "application/vnd.gravitino.v1+json",
        "Content-Type": "application/json"
    }
    
    try:
        # Connect to Trino
        conn = trino_api.connect(
            host=trino_host,
            port=8080,
            user="admin",
            catalog="catalog_iceberg"
        )
        cursor = conn.cursor()
        
        # Show all schemas in catalog_iceberg
        cursor.execute("SHOW SCHEMAS")
        schemas = [r[0] for r in cursor.fetchall()]
        print(f"[Reset Tools] Found schemas in Trino: {schemas}")
        
        for schema in schemas:
            if schema.startswith("tenant_"):
                print(f"[Reset Tools] Cleaning schema: {schema}")
                
                # Connect to this specific schema to drop tables
                try:
                    schema_conn = trino_api.connect(
                        host=trino_host,
                        port=8080,
                        user="admin",
                        catalog="catalog_iceberg",
                        schema=schema
                    )
                    schema_cursor = schema_conn.cursor()
                    schema_cursor.execute("SHOW TABLES")
                    tables = [r[0] for r in schema_cursor.fetchall()]
                    for table in tables:
                        drop_table_sql = f'DROP TABLE IF EXISTS "{table}"'
                        print(f"[Reset Tools] Trino: {drop_table_sql}")
                        schema_cursor.execute(drop_table_sql)
                    schema_cursor.close()
                    schema_conn.close()
                except Exception as e:
                    print(f"[Reset Tools] Error dropping tables in schema {schema}: {str(e)}")
                
                # Drop the schema itself in Trino
                try:
                    drop_schema_sql = f'DROP SCHEMA IF EXISTS "{schema}"'
                    print(f"[Reset Tools] Trino: {drop_schema_sql}")
                    cursor.execute(drop_schema_sql)
                except Exception as e:
                    print(f"[Reset Tools] Error dropping schema {schema} in Trino: {str(e)}")
                    
                # Drop in Gravitino
                try:
                    grav_url = f"{GRAVITINO_URL}/api/metalakes/{METALAKE_NAME}/catalogs/{CATALOG_NAME}/schemas/{schema}"
                    res = requests.delete(grav_url, headers=headers)
                    print(f"[Reset Tools] Gravitino: Deleted schema '{schema}', status={res.status_code}")
                except Exception as e:
                    print(f"[Reset Tools] Error deleting schema {schema} in Gravitino: {str(e)}")
                    
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"[Reset Tools] Error connecting to Trino or listing schemas: {str(e)}")
        
    # 2. Delete all S3 bucket contents (SeaweedFS S3)
    try:
        s3 = get_s3_client()
        paginator = s3.get_paginator('list_objects_v2')
        pages = paginator.paginate(Bucket=LAKEHOUSE_BUCKET)
        
        delete_keys = []
        for page in pages:
            if 'Contents' in page:
                for obj in page['Contents']:
                    delete_keys.append({'Key': obj['Key']})
                    
        if delete_keys:
            print(f"[Reset Tools] SeaweedFS S3: Found {len(delete_keys)} objects in bucket '{LAKEHOUSE_BUCKET}'")
            for i in range(0, len(delete_keys), 1000):
                chunk = delete_keys[i:i+1000]
                s3.delete_objects(Bucket=LAKEHOUSE_BUCKET, Delete={'Objects': chunk})
            print(f"[Reset Tools] SeaweedFS S3: Deleted all objects in bucket '{LAKEHOUSE_BUCKET}'")
        else:
            print("[Reset Tools] SeaweedFS S3: Bucket is already empty.")
    except Exception as e:
        print(f"[Reset Tools] Error cleaning S3 bucket: {str(e)}")
        
    # 3. Reset Keycloak
    try:
        print("[Reset Tools] Keycloak: Cleaning up realm...")
        from app.services.keycloak_service import KeycloakService, REALM_NAME
        admin = KeycloakService._get_admin_client(realm="master")
        realms = admin.get_realms()
        if REALM_NAME in [r["realm"] for r in realms]:
            print(f"[Reset Tools] Keycloak: Deleting realm '{REALM_NAME}'...")
            admin.delete_realm(REALM_NAME)
        print("[Reset Tools] Keycloak: Re-initializing realm...")
        KeycloakService.initialize_keycloak()
        print("[Reset Tools] Keycloak: Cleanup complete!")
    except Exception as e:
        print(f"[Reset Tools] Error resetting Keycloak: {str(e)}")

    # 4. Reload Dagster workspace
    reload_dagster_workspace()
    print("[Reset Tools] Full cleanup complete!")

if __name__ == "__main__":
    reset_all_tools()
