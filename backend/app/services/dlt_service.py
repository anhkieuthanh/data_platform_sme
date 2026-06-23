import os
import requests
import json
import re
import csv
import io
from sqlalchemy import create_engine, inspect, text
import dlt
from dlt.sources.sql_database import sql_database
import s3fs
import pyarrow.parquet as pq
import pyarrow as pa
from trino.dbapi import connect
from datetime import datetime
import boto3
from botocore.exceptions import ClientError

# Endpoint của SeaweedFS trong mạng docker bridge
SEAWEEDFS_S3_ENDPOINT = os.getenv("S3_ENDPOINT", os.getenv("SEAWEEDFS_S3_ENDPOINT", "http://seaweedfs:8333"))
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY_ID", "aws_access_key")
S3_SECRET_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "aws_secret_key")
LAKEHOUSE_BUCKET = os.getenv("LAKEHOUSE_BUCKET", "lakehouse")

def get_s3_client():
    """Tạo boto3 S3 client kết nối tới SeaweedFS."""
    return boto3.client(
        "s3",
        endpoint_url=SEAWEEDFS_S3_ENDPOINT,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY,
        region_name="us-east-1"
    )

def init_seaweedfs_bucket():
    """Tự động khởi tạo S3 Bucket 'lakehouse' trên SeaweedFS nếu chưa tồn tại."""
    try:
        s3 = get_s3_client()
        try:
            s3.head_bucket(Bucket=LAKEHOUSE_BUCKET)
            print(f"[SeaweedFS] Bucket '{LAKEHOUSE_BUCKET}' already exists.")
        except ClientError:
            s3.create_bucket(Bucket=LAKEHOUSE_BUCKET)
            print(f"[SeaweedFS] Created bucket '{LAKEHOUSE_BUCKET}' successfully.")
    except Exception as e:
        print(f"[SeaweedFS] Failed to initialize bucket: {str(e)}")


def extract_spreadsheet_id(url: str) -> str:
    """Trích xuất Spreadsheet ID từ Google Sheets URL."""
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url)
    if match:
        return match.group(1)
    return url

def download_public_sheet_csv(spreadsheet_id: str, sheet_name: str) -> list:
    """Tải dữ liệu public Google Sheets dưới dạng CSV và chuyển đổi sang list dict."""
    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/gviz/tq?tqx=out:csv&sheet={requests.utils.quote(sheet_name)}"
    res = requests.get(url, timeout=15)
    if res.status_code != 200:
        raise Exception(f"Không thể tải dữ liệu Google Sheet (HTTP {res.status_code}). Vui lòng đảm bảo bảng tính được chia sẻ công khai.")
    
    f = io.StringIO(res.text)
    reader = csv.DictReader(f)
    rows = []
    for row in reader:
        clean_row = {}
        for k, v in row.items():
            if not k:
                continue
            # Chuẩn hóa tên cột: chỉ chứa ký tự chữ, số và dấu gạch dưới, không bắt đầu bằng số
            clean_key = re.sub(r"[^a-zA-Z0-9_]", "_", k.strip().lower())
            clean_key = re.sub(r"_+", "_", clean_key).strip("_")
            if not clean_key:
                clean_key = "column_val"
            if not clean_key[0].isalpha() and clean_key[0] != '_':
                clean_key = "_" + clean_key
            
            # Chuẩn hóa kiểu dữ liệu thô
            val = v.strip() if v else ""
            if val.lower() == "true":
                clean_row[clean_key] = True
            elif val.lower() == "false":
                clean_row[clean_key] = False
            else:
                try:
                    if "." in val:
                        clean_row[clean_key] = float(val)
                    else:
                        clean_row[clean_key] = int(val)
                except ValueError:
                    clean_row[clean_key] = val
        rows.append(clean_row)
    return rows

def verify_connection(db_type, host, port, username, password, db_name):
    """Kiểm tra kết nối thử tới Database nguồn hoặc Google Sheets."""
    if db_type == "google_sheets":
        spreadsheet_id = extract_spreadsheet_id(host)
        if not spreadsheet_id:
            return False, "Invalid Google Sheets URL format."
        try:
            url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/gviz/tq?tqx=out:csv"
            res = requests.get(url, timeout=10)
            if res.status_code == 200:
                return True, "Success"
            else:
                return False, f"Could not connect to Google Sheet (HTTP {res.status_code}). Ensure the link is publicly shared."
        except Exception as e:
            return False, f"Google Sheets connection failed: {str(e)}"

    if db_type == "mongodb":
        from pymongo import MongoClient
        try:
            if username and password:
                mongo_uri = f"mongodb://{username}:{password}@{host}:{port}/{db_name}?authSource={db_name}"
            else:
                mongo_uri = f"mongodb://{host}:{port}/{db_name}"
            client = MongoClient(mongo_uri, serverSelectionTimeoutMS=3000)
            client.server_info()
            return True, "Success"
        except Exception as e:
            err_msg = str(e)
            if host in ("localhost", "127.0.0.1") and os.path.exists("/.dockerenv"):
                err_msg += " (Tip: Since the backend is running inside Docker, use 'host.docker.internal' instead of 'localhost' to connect to the database on your macOS/Windows host)"
            return False, f"MongoDB connection failed: {err_msg}"

    driver_map = {
        "postgresql": "postgresql",
        "mysql": "mysql+pymysql"
    }
    driver = driver_map.get(db_type, db_type)
    db_url = f"{driver}://{username}:{password}@{host}:{port}/{db_name}"
    
    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Success"
    except Exception as e:
        err_msg = str(e)
        if host in ("localhost", "127.0.0.1") and os.path.exists("/.dockerenv"):
            err_msg += " (Tip: Since the backend is running inside Docker, use 'host.docker.internal' instead of 'localhost' to connect to the database on your macOS/Windows host)"
        return False, err_msg



def discover_schema(db_type, host, port, username, password, db_name):
    """Quét cấu trúc bảng của Database nguồn hoặc các tab sheet trong Google Sheets."""
    if db_type == "google_sheets":
        spreadsheet_id = extract_spreadsheet_id(host)
        try:
            import zipfile
            import xml.etree.ElementTree as ET
            export_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=xlsx"
            res = requests.get(export_url, timeout=15)
            if res.status_code == 200:
                with zipfile.ZipFile(io.BytesIO(res.content)) as z:
                    with z.open("xl/workbook.xml") as f:
                        tree = ET.parse(f)
                        root = tree.getroot()
                        sheets = []
                        for elem in root.iter():
                            if elem.tag.endswith("sheet"):
                                name = elem.attrib.get("name")
                                if name:
                                    sheets.append(name)
                        if sheets:
                            return sheets
            
            # Fallback to regex parser if XLSX export fails
            res = requests.get(host, timeout=10)
            # Dùng regex bóc tách các tên sheet tab từ script tags (bootstrapData) của google sheets
            matches = re.findall(r'"name"\s*:\s*"([^"]+)"', res.text)
            if matches:
                blacklist = {"template", "user", "viewer", "bootstrapData", "spreadsheet"}
                sheets = []
                for m in matches:
                    if m not in blacklist and m not in sheets and not m.startswith("http") and len(m) < 50:
                        sheets.append(m)
                if sheets:
                    return sheets
            return ["Sheet1"]
        except Exception as e:
            print(f"[Google-Sheets] Discovery error: {str(e)}")
            return ["Sheet1"]

    if db_type == "mongodb":
        from pymongo import MongoClient
        try:
            if username and password:
                mongo_uri = f"mongodb://{username}:{password}@{host}:{port}/{db_name}?authSource={db_name}"
            else:
                mongo_uri = f"mongodb://{host}:{port}/{db_name}"
            client = MongoClient(mongo_uri)
            db = client[db_name]
            collections = db.list_collection_names()
            return [c for c in collections if not c.startswith("system.")]
        except Exception as e:
            err_msg = str(e)
            if host in ("localhost", "127.0.0.1") and os.path.exists("/.dockerenv"):
                err_msg += " (Tip: Since the backend is running inside Docker, use 'host.docker.internal' instead of 'localhost' to connect to the database on your macOS/Windows host)"
            raise Exception(f"Failed to scan MongoDB collections: {err_msg}")

    driver_map = {
        "postgresql": "postgresql",
        "mysql": "mysql+pymysql"
    }
    driver = driver_map.get(db_type, db_type)
    db_url = f"{driver}://{username}:{password}@{host}:{port}/{db_name}"
    
    try:
        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        return tables
    except Exception as e:
        raise Exception(f"Failed to scan schema: {str(e)}")



def map_arrow_type_to_trino(field_type):
    """Ánh xạ kiểu dữ liệu của PyArrow sang Trino SQL types."""
    if pa.types.is_integer(field_type):
        return "INTEGER"
    elif pa.types.is_floating(field_type):
        return "DOUBLE"
    elif pa.types.is_boolean(field_type):
        return "BOOLEAN"
    elif pa.types.is_timestamp(field_type) or pa.types.is_date(field_type):
        return "TIMESTAMP"
    elif pa.types.is_list(field_type):
        return "ARRAY(VARCHAR)"
    else:
        return "VARCHAR"

def format_trino_value(val):
    """Format các giá trị Python tương ứng với cú pháp SQL của Trino."""
    if val is None:
        return "NULL"
    elif isinstance(val, bool):
        return "true" if val else "false"
    elif isinstance(val, (int, float)):
        return str(val)
    elif isinstance(val, list):
        items = [format_trino_value(x) for x in val]
        return f"ARRAY[{', '.join(items)}]"
    elif isinstance(val, dict):
        str_val = json.dumps(val)
        escaped = str_val.replace("'", "''")
        return f"'{escaped}'"
    elif isinstance(val, datetime):
        return f"TIMESTAMP '{val.strftime('%Y-%m-%d %H:%M:%S.%f')}'"
    else:
        escaped = str(val).replace("'", "''")
        return f"'{escaped}'"

def sync_parquet_to_trino(dataset_name, tables):
    """Đọc dữ liệu Parquet từ SeaweedFS S3 và tạo/ghi đè bảng Iceberg trong Trino."""
    from app.services.gravitino_service import create_schema_if_not_exists
    
    # 1. Đảm bảo schema đã tồn tại trong Gravitino / Trino
    create_schema_if_not_exists(dataset_name)
    
    # 2. Khởi tạo kết nối s3fs đến SeaweedFS
    fs = s3fs.S3FileSystem(
        key=S3_ACCESS_KEY,
        secret=S3_SECRET_KEY,
        client_kwargs={"endpoint_url": SEAWEEDFS_S3_ENDPOINT},
        use_listings_cache=False
    )
    fs.invalidate_cache()
    
    # 3. Khởi tạo kết nối Trino
    trino_url = os.getenv("TRINO_HOST", "trino")
    trino_conn = connect(
        host=trino_url,
        port=8080,
        user="admin",
        catalog="catalog_iceberg",
        schema=dataset_name
    )
    trino_cursor = trino_conn.cursor()
    
    total_records = 0
    total_bytes = 0
    try:
        for table_name in tables:
            clean_table_name = re.sub(r"[^a-zA-Z0-9_]", "_", table_name.strip().lower())
            clean_table_name = re.sub(r"_+", "_", clean_table_name).strip("_")
            if not clean_table_name:
                clean_table_name = "table_val"

            dataset_path = f"{LAKEHOUSE_BUCKET}/{dataset_name}/{clean_table_name}"
            # Lấy các file parquet
            files = fs.glob(f"{dataset_path}/*.parquet")
            if not files:
                files = [f for f in fs.glob(f"{dataset_path}*") if f.endswith(".parquet")]
                
            # Thử tìm với tên bảng gốc
            if not files:
                orig_path = f"{LAKEHOUSE_BUCKET}/{dataset_name}/{table_name}"
                files = fs.glob(f"{orig_path}/*.parquet")
                if not files:
                    files = [f for f in fs.glob(f"{orig_path}*") if f.endswith(".parquet")]
            
            # Thử tìm với tên bảng dạng chữ thường (lowercase)
            if not files:
                lower_path = f"{LAKEHOUSE_BUCKET}/{dataset_name}/{table_name.lower()}"
                files = fs.glob(f"{lower_path}/*.parquet")
                if not files:
                    files = [f for f in fs.glob(f"{lower_path}*") if f.endswith(".parquet")]
                    
            # Thử tìm với tên bảng dạng snake case (chuẩn hóa dlt)
            if not files:
                normalized_name = re.sub(r"[^a-zA-Z0-9_]", "_", table_name.strip().lower())
                normalized_name = re.sub(r"_+", "_", normalized_name).strip("_")
                norm_path = f"{LAKEHOUSE_BUCKET}/{dataset_name}/{normalized_name}"
                files = fs.glob(f"{norm_path}/*.parquet")
                if not files:
                    files = [f for f in fs.glob(f"{norm_path}*") if f.endswith(".parquet")]
                
            if not files:
                print(f"[Trino-Sync] No parquet files found for table '{clean_table_name}' under path '{dataset_path}'")
                continue
                
            # Tích lũy dung lượng bytes
            for f in files:
                try:
                    total_bytes += fs.size(f)
                except Exception as e:
                    print(f"[Trino-Sync] Error getting size of file {f}: {str(e)}")
                
            print(f"[Trino-Sync] Reading parquet files for table '{clean_table_name}': {files}")
            import pyarrow.dataset as ds
            # Read schema from each file and unify them to handle schema evolution
            schemas = [pq.read_schema(f, filesystem=fs) for f in files]
            unified_schema = pa.unify_schemas(schemas)
            
            # Read all parquet files using dataset API with unified schema
            dataset = ds.dataset(files, filesystem=fs, schema=unified_schema)
            arrow_table = dataset.to_table()
            rows = arrow_table.to_pylist()
            total_records += len(rows)
            
            # Xây dựng schema Trino dựa trên các cột trong parquet file
            columns_def = []
            for col_name in arrow_table.schema.names:
                field = arrow_table.schema.field(col_name)
                trino_type = map_arrow_type_to_trino(field.type)
                columns_def.append(f'"{col_name}" {trino_type}')
                
            # Drop bảng cũ nếu tồn tại
            drop_sql = f'DROP TABLE IF EXISTS "{clean_table_name}"'
            print(f"[Trino-Sync] Executing: {drop_sql}")
            trino_cursor.execute(drop_sql)
            
            # Tạo bảng mới trong Iceberg
            create_sql = f'CREATE TABLE "{clean_table_name}" (\n  ' + ",\n  ".join(columns_def) + "\n)"
            print(f"[Trino-Sync] Executing: {create_sql}")
            trino_cursor.execute(create_sql)
            
            # Insert từng hàng dữ liệu
            for row in rows:
                val_strs = []
                for col_name in arrow_table.schema.names:
                    val_strs.append(format_trino_value(row[col_name]))
                insert_sql = f'INSERT INTO "{clean_table_name}" VALUES ({", ".join(val_strs)})'
                trino_cursor.execute(insert_sql)
                
            print(f"[Trino-Sync] Synced table '{clean_table_name}' ({len(rows)} rows) into Trino successfully.")
        return {"records_count": total_records, "bytes_synced": total_bytes}
    except Exception as e:
        print(f"[Trino-Sync] Error during Trino synchronization: {str(e)}")
        raise e
    finally:
        trino_cursor.close()
        trino_conn.close()

def trigger_sync(db_type, host, port, username, password, db_name, tables, dataset_name=None):
    """Kích hoạt dlt pipeline để nạp dữ liệu từ nguồn (CSDL / Google Sheets) vào SeaweedFS S3."""
    init_seaweedfs_bucket()

    if not dataset_name:
        dataset_name = db_name if db_name else "google_sheets"

    # Cấu hình credentials cho Filesystem (S3) Destination
    os.environ["DESTINATION__FILESYSTEM__CREDENTIALS__AWS_ACCESS_KEY_ID"] = S3_ACCESS_KEY
    os.environ["DESTINATION__FILESYSTEM__CREDENTIALS__AWS_SECRET_ACCESS_KEY"] = S3_SECRET_KEY
    os.environ["DESTINATION__FILESYSTEM__BUCKET_URL"] = f"s3://{LAKEHOUSE_BUCKET}"
    os.environ["DESTINATION__FILESYSTEM__CREDENTIALS__ENDPOINT_URL"] = SEAWEEDFS_S3_ENDPOINT
    
    # Thiết lập pipeline
    pipeline = dlt.pipeline(
        pipeline_name=f"{dataset_name}_to_lakehouse",
        destination="filesystem",
        dataset_name=dataset_name
    )

    try:
        if db_type == "google_sheets":
            spreadsheet_id = extract_spreadsheet_id(host)
            resources = []
            
            # Xây dựng các resources động cho dlt tương ứng với từng sheet tab
            for tab_name in tables:
                rows = download_public_sheet_csv(spreadsheet_id, tab_name)
                if not rows:
                    continue
                
                # Chuẩn hóa tên resource/bảng thành tên hợp lệ cho Trino/Gravitino
                clean_name = re.sub(r"[^a-zA-Z0-9_]", "_", tab_name.strip().lower())
                clean_name = re.sub(r"_+", "_", clean_name).strip("_")
                if not clean_name:
                    clean_name = "sheet_tab"
                
                # Hàm bao đóng để tránh lỗi ghi đè dữ liệu tab khi dlt load
                def make_res(tab_data, name):
                    @dlt.resource(name=name, write_disposition="replace")
                    def dynamic_resource():
                        yield tab_data
                    return dynamic_resource
                
                resources.append(make_res(rows, clean_name))
            
            if not resources:
                raise Exception("No valid data found in the selected sheet tabs.")
                
            load_info = pipeline.run(
                resources,
                loader_file_format="parquet",
                schema_contract={"tables": "evolve", "columns": "evolve"}
            )
        elif db_type == 'mongodb':
            from pymongo import MongoClient
            if username and password:
                mongo_uri = f'mongodb://{username}:{password}@{host}:{port}/{db_name}?authSource={db_name}'
            else:
                mongo_uri = f'mongodb://{host}:{port}/{db_name}'
            
            client = MongoClient(mongo_uri)
            db = client[db_name]
            
            resources = []
            for col_name in tables:
                clean_name = re.sub(r'[^a-zA-Z0-9_]', '_', col_name.strip().lower()).strip('_')
                if not clean_name:
                    clean_name = 'collection_val'
                
                def make_mongo_res(collection_obj, name):
                    @dlt.resource(name=name, write_disposition='replace')
                    def mongo_resource():
                        for doc in collection_obj.find():
                            if '_id' in doc:
                                doc['_id'] = str(doc['_id'])
                            yield doc
                    return mongo_resource
                
                resources.append(make_mongo_res(db[col_name], clean_name))
                
            load_info = pipeline.run(
                resources,
                loader_file_format='parquet',
                schema_contract={'tables': 'evolve', 'columns': 'evolve'}
            )
        else:
            driver_map = {
                'postgresql': 'postgresql',
                'mysql': 'mysql+pymysql'
            }
            driver = driver_map.get(db_type, db_type)
            db_url = f'{driver}://{username}:{password}@{host}:{port}/{db_name}'
            
            source = sql_database(db_url).with_resources(*tables)
            load_info = pipeline.run(
                source,
                loader_file_format='parquet',
                schema_contract={'tables': 'evolve', 'columns': 'evolve'}
            )
        
        # Đồng bộ hóa các Parquet files từ S3 sang bảng Iceberg trong Trino
        stats = sync_parquet_to_trino(dataset_name, tables)
        
        return {
            "status": "success",
            "load_info": str(load_info),
            "records_count": stats.get("records_count", 0),
            "bytes_synced": stats.get("bytes_synced", 0)
        }
    except Exception as e:
        err_msg = str(e)
        if host in ("localhost", "127.0.0.1") and os.path.exists("/.dockerenv"):
            err_msg += " (Tip: Since the backend is running inside Docker, use 'host.docker.internal' instead of 'localhost' to connect to the database on your macOS/Windows host)"
        return {
            "status": "failed",
            "error": err_msg
        }
