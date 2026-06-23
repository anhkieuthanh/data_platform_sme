import os
import requests

GRAVITINO_URL = os.getenv("GRAVITINO_URL", "http://gravitino:8090")
METALAKE_NAME = os.getenv("GRAVITINO_METALAKE", "demo_metalake")
CATALOG_NAME = os.getenv("GRAVITINO_CATALOG", "catalog_iceberg")
HEADERS = {
    "Accept": "application/vnd.gravitino.v1+json",
    "Content-Type": "application/json"
}

def create_metalake_if_not_exists():
    """Tạo metalake nếu chưa tồn tại trong Gravitino."""
    url = f"{GRAVITINO_URL}/api/metalakes"
    
    # Check if exists
    try:
        response = requests.get(f"{url}/{METALAKE_NAME}", headers=HEADERS)
        if response.status_code == 200:
            print(f"[Gravitino] Metalake '{METALAKE_NAME}' already exists.")
            return True
    except Exception as e:
        print(f"[Gravitino] Error checking metalake: {str(e)}")

    # Create it
    payload = {
        "name": METALAKE_NAME,
        "comment": "Metalake for SME Data Platform Demo"
    }
    try:
        response = requests.post(url, json=payload, headers=HEADERS)
        if response.status_code in [200, 201]:
            print(f"[Gravitino] Metalake '{METALAKE_NAME}' created successfully.")
            return True
        else:
            print(f"[Gravitino] Failed to create metalake: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[Gravitino] Exception creating metalake: {str(e)}")
    return False

def create_catalog_if_not_exists():
    """Tạo Iceberg Lakehouse catalog trong metalake nếu chưa tồn tại."""
    url = f"{GRAVITINO_URL}/api/metalakes/{METALAKE_NAME}/catalogs"
    
    # Check if exists
    try:
        response = requests.get(f"{url}/{CATALOG_NAME}", headers=HEADERS)
        if response.status_code == 200:
            print(f"[Gravitino] Catalog '{CATALOG_NAME}' already exists.")
            return True
    except Exception as e:
        print(f"[Gravitino] Error checking catalog: {str(e)}")

    # S3 Storage properties
    s3_endpoint = os.getenv("S3_ENDPOINT", "http://seaweedfs:8333")
    s3_access_key = os.getenv("S3_ACCESS_KEY_ID", "aws_access_key")
    s3_secret_key = os.getenv("S3_SECRET_ACCESS_KEY", "aws_secret_key")
    lakehouse_bucket = os.getenv("LAKEHOUSE_BUCKET", "lakehouse")

    payload = {
        "name": CATALOG_NAME,
        "type": "RELATIONAL",
        "provider": "lakehouse-iceberg",
        "comment": "Lakehouse Iceberg Catalog on SeaweedFS",
        "properties": {
            # --- Iceberg JDBC catalog backend ---
            "catalog-backend": "jdbc",
            "uri": os.getenv("GRAVITINO_JDBC_URI", "jdbc:postgresql://postgres:5432/gravitino_db"),
            "jdbc-driver": "org.postgresql.Driver",
            "jdbc-user": os.getenv("GRAVITINO_JDBC_USER", "postgres"),
            "jdbc-password": os.getenv("GRAVITINO_JDBC_PASSWORD", "postgres"),
            "warehouse": f"s3://{lakehouse_bucket}/iceberg",
            # --- Gravitino server-side S3 access (for metadata operations) ---
            "io-impl": "org.apache.iceberg.aws.s3.S3FileIO",
            "s3-endpoint": s3_endpoint,
            "s3-access-key-id": s3_access_key,
            "s3-secret-access-key": s3_secret_key,
            "s3-path-style-access": "true",
            "s3-region": "us-east-1",
            # --- Trino-side native S3 file system (for Iceberg data/metadata I/O) ---
            "trino.bypass.fs.native-s3.enabled": "true",
            "trino.bypass.s3.endpoint": s3_endpoint,
            "trino.bypass.s3.path-style-access": "true",
            "trino.bypass.s3.aws-access-key": s3_access_key,
            "trino.bypass.s3.aws-secret-key": s3_secret_key,
            "trino.bypass.s3.region": "us-east-1",
            "trino.bypass.iceberg.add-files-procedure.enabled": "true",
            "trino.bypass.iceberg.register-table-procedure.enabled": "true"
        }
    }
    try:
        response = requests.post(url, json=payload, headers=HEADERS)
        if response.status_code in [200, 201]:
            print(f"[Gravitino] Catalog '{CATALOG_NAME}' created successfully.")
            return True
        else:
            print(f"[Gravitino] Failed to create catalog: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[Gravitino] Exception creating catalog: {str(e)}")
    return False

def delete_catalog():
    """Xoá catalog hiện tại để tạo lại với config mới."""
    url = f"{GRAVITINO_URL}/api/metalakes/{METALAKE_NAME}/catalogs/{CATALOG_NAME}"
    try:
        # Force delete with cascade
        response = requests.delete(f"{url}?force=true", headers=HEADERS)
        if response.status_code in [200, 204]:
            print(f"[Gravitino] Catalog '{CATALOG_NAME}' deleted successfully.")
            return True
        else:
            print(f"[Gravitino] Failed to delete catalog: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[Gravitino] Exception deleting catalog: {str(e)}")
    return False

def create_schema_if_not_exists(schema_name: str):
    """Tạo schema (database) trong catalog nếu chưa tồn tại."""
    url = f"{GRAVITINO_URL}/api/metalakes/{METALAKE_NAME}/catalogs/{CATALOG_NAME}/schemas"
    
    # Check if exists
    try:
        response = requests.get(f"{url}/{schema_name}", headers=HEADERS)
        if response.status_code == 200:
            print(f"[Gravitino] Schema '{schema_name}' already exists.")
            return True
    except Exception as e:
        print(f"[Gravitino] Error checking schema: {str(e)}")

    # Create schema
    payload = {
        "name": schema_name,
        "comment": f"Schema database for {schema_name}"
    }
    try:
        response = requests.post(url, json=payload, headers=HEADERS)
        if response.status_code in [200, 201]:
            print(f"[Gravitino] Schema '{schema_name}' created successfully.")
            return True
        else:
            print(f"[Gravitino] Failed to create schema: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[Gravitino] Exception creating schema: {str(e)}")
    return False

def init_gravitino():
    """Khởi tạo toàn bộ metalake và catalog khi server backend boot up."""
    print("[Gravitino] Initializing Gravitino metadata services...")
    if create_metalake_if_not_exists():
        create_catalog_if_not_exists()
