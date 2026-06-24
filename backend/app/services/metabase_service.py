import os
import time
import requests
from jose import jwt

METABASE_INTERNAL_URL = os.getenv("METABASE_INTERNAL_URL", "http://metabase:3000")
METABASE_URL = os.getenv("METABASE_URL", "http://localhost:3001")
METABASE_EMBED_SECRET = os.getenv("METABASE_EMBED_SECRET", "secret_metabase_token_embedding_key_12345")
METABASE_USER = os.getenv("METABASE_USER", "0995666099a@gmail.com")
METABASE_PASSWORD = os.getenv("METABASE_PASSWORD", "admin123")

TEMPLATE_DB_NAME = "Template DB (Postgres)"
TEMPLATE_DASHBOARD_NAME = "Template Dashboard"

_session_token = None
_token_expiry = 0
_last_fail_time = 0

class MetabaseService:
    @staticmethod
    def _get_headers():
        """Đăng nhập vào Metabase và trả về Session Headers (có cache và tránh spam)."""
        global _session_token, _token_expiry, _last_fail_time
        
        now = time.time()
        # Tránh spam Metabase khi đang bị lỗi hoặc chưa setup xong để tránh rate-limit
        if _last_fail_time and (now - _last_fail_time < 15):
            raise Exception("Metabase authentication is cooling down to prevent rate-limiting.")
            
        if _session_token and now < _token_expiry:
            return {
                "X-Metabase-Session": _session_token,
                "Content-Type": "application/json"
            }
            
        url = f"{METABASE_INTERNAL_URL}/api/session"
        payload = {
            "username": METABASE_USER,
            "password": METABASE_PASSWORD
        }
        try:
            res = requests.post(url, json=payload, timeout=10)
            res.raise_for_status()
            token = res.json().get("id")
            _session_token = token
            _token_expiry = now + 600  # Cache token trong 10 phút
            _last_fail_time = 0
            return {
                "X-Metabase-Session": token,
                "Content-Type": "application/json"
            }
        except Exception as e:
            _last_fail_time = now
            _session_token = None
            _token_expiry = 0
            print(f"[Metabase] Failed to authenticate: {str(e)}")
            raise e

    @staticmethod
    def get_database_by_name(name: str):
        """Lấy thông tin Database theo tên."""
        try:
            headers = MetabaseService._get_headers()
            url = f"{METABASE_INTERNAL_URL}/api/database"
            res = requests.get(url, headers=headers, timeout=10)
            res.raise_for_status()
            res_json = res.json()
            # Metabase API đôi khi trả về dict có key "data" chứa list dbs
            dbs = res_json.get("data", res_json) if isinstance(res_json, dict) else res_json
            for db in dbs:
                if isinstance(db, dict) and db.get("name") == name:
                    return db
            return None
        except Exception as e:
            print(f"[Metabase] Error getting database: {str(e)}")
            return None

    @staticmethod
    def get_dashboard_by_name(name: str):
        """Lấy thông tin Dashboard theo tên."""
        try:
            headers = MetabaseService._get_headers()
            url = f"{METABASE_INTERNAL_URL}/api/dashboard"
            res = requests.get(url, headers=headers, timeout=10)
            res.raise_for_status()
            dashboards = res.json()
            for dash in dashboards:
                if dash.get("name") == name:
                    return dash
            return None
        except Exception as e:
            print(f"[Metabase] Error getting dashboard: {str(e)}")
            return None

    @staticmethod
    def create_postgres_template_database():
        """Tạo Template DB chỉ tới mock_source_db của Postgres."""
        headers = MetabaseService._get_headers()
        url = f"{METABASE_INTERNAL_URL}/api/database"
        payload = {
            "name": TEMPLATE_DB_NAME,
            "engine": "postgres",
            "details": {
                "host": os.getenv("POSTGRES_HOST", "postgres"),
                "port": int(os.getenv("POSTGRES_PORT", "5432")),
                "dbname": os.getenv("MOCK_SOURCE_DB", "mock_source_db"),
                "user": os.getenv("POSTGRES_USER", "postgres"),
                "password": os.getenv("POSTGRES_PASSWORD", "postgres"),
                "ssl": False
            }
        }
        res = requests.post(url, json=payload, headers=headers, timeout=10)
        res.raise_for_status()
        return res.json()

    @staticmethod
    def create_template_dashboard(db_id: int):
        """Tạo Dashboard mẫu và 3 cards KPI tiêu chuẩn."""
        headers = MetabaseService._get_headers()
        
        # 1. Tạo 3 standard cards
        card_queries = [
            {
                "name": "Total Sales Revenue",
                "query": "SELECT SUM(p.price * o.quantity) AS total_revenue FROM orders o JOIN products p ON o.product_id = p.id WHERE o.status = 'completed'"
            },
            {
                "name": "Total Orders",
                "query": "SELECT COUNT(*) AS total_orders FROM orders WHERE status = 'completed'"
            },
            {
                "name": "Active Customers",
                "query": "SELECT COUNT(DISTINCT email) AS active_users FROM users"
            }
        ]
        
        card_ids = []
        for q in card_queries:
            card_payload = {
                "name": q["name"],
                "dataset_query": {
                    "database": db_id,
                    "type": "native",
                    "native": {
                        "query": q["query"]
                    }
                },
                "display": "scalar",
                "visualization_settings": {}
            }
            card_res = requests.post(f"{METABASE_INTERNAL_URL}/api/card", json=card_payload, headers=headers, timeout=10)
            card_res.raise_for_status()
            card_ids.append(card_res.json()["id"])
            
        # 2. Tạo Dashboard
        dash_payload = {
            "name": TEMPLATE_DASHBOARD_NAME,
            "description": "Template dashboard with standard KPI cards"
        }
        dash_res = requests.post(f"{METABASE_INTERNAL_URL}/api/dashboard", json=dash_payload, headers=headers, timeout=10)
        dash_res.raise_for_status()
        dash_id = dash_res.json()["id"]
        
        # 3. Thêm các cards vào Dashboard
        # Sử dụng API PUT /api/dashboard/:id/cards cho bulk update
        cards_payload = []
        positions = [
            {"row": 0, "col": 0, "size_x": 8, "size_y": 3},
            {"row": 0, "col": 8, "size_x": 8, "size_y": 3},
            {"row": 0, "col": 16, "size_x": 8, "size_y": 3}
        ]
        for idx, cid in enumerate(card_ids):
            cards_payload.append({
                "id": -1 - idx, # Cần ID âm để thêm mới
                "card_id": cid,
                "row": positions[idx]["row"],
                "col": positions[idx]["col"],
                "size_x": positions[idx]["size_x"],
                "size_y": positions[idx]["size_y"]
            })
            
        cards_res = requests.put(f"{METABASE_INTERNAL_URL}/api/dashboard/{dash_id}/cards", json={"cards": cards_payload}, headers=headers, timeout=10)
        cards_res.raise_for_status()
        
        # 4. Bật embedding cho template dashboard
        embed_payload = {"enable_embedding": True}
        embed_res = requests.put(f"{METABASE_INTERNAL_URL}/api/dashboard/{dash_id}", json=embed_payload, headers=headers, timeout=10)
        embed_res.raise_for_status()
        
        print(f"[Metabase] Template dashboard created successfully with ID: {dash_id}")
        return dash_id

    @staticmethod
    def setup_template_database_and_dashboard():
        """Tự động khởi tạo database mẫu và dashboard mẫu nếu chưa tồn tại."""
        try:
            db = MetabaseService.get_database_by_name(TEMPLATE_DB_NAME)
            if not db:
                print(f"[Metabase] Creating '{TEMPLATE_DB_NAME}'...")
                db = MetabaseService.create_postgres_template_database()
            
            db_id = db["id"]
            
            dash = MetabaseService.get_dashboard_by_name(TEMPLATE_DASHBOARD_NAME)
            if not dash:
                print(f"[Metabase] Creating '{TEMPLATE_DASHBOARD_NAME}'...")
                MetabaseService.create_template_dashboard(db_id)
            else:
                print(f"[Metabase] Template dashboard already exists.")
            return True
        except Exception as e:
            print(f"[Metabase] Error in setup_template_database_and_dashboard: {str(e)}")
            return False

    @staticmethod
    def register_tenant_trino_database(tenant_id: str, schema_name: str):
        """Đăng ký Trino database connection mới cho tenant."""
        db_name = f"Trino - {tenant_id}"
        db = MetabaseService.get_database_by_name(db_name)
        if db:
            # Nếu đã tồn tại nhưng schema khác (chẳng hạn tenant kết nối nguồn mới), ta cập nhật details
            details = db.get("details", {})
            if details.get("schema") != schema_name:
                print(f"[Metabase] Updating schema details for database '{db_name}' to '{schema_name}'...")
                headers = MetabaseService._get_headers()
                payload = {
                    "details": {
                        "host": os.getenv("TRINO_HOST", "trino"),
                        "port": int(os.getenv("TRINO_PORT", "8080")),
                        "catalog": os.getenv("GRAVITINO_CATALOG", "catalog_iceberg"),
                        "schema": schema_name,
                        "user": os.getenv("TRINO_USER", "admin"),
                        "ssl": False
                    }
                }
                res = requests.put(f"{METABASE_INTERNAL_URL}/api/database/{db['id']}", json=payload, headers=headers, timeout=10)
                res.raise_for_status()
                return db["id"]
            return db["id"]

        print(f"[Metabase] Registering new Trino Database '{db_name}'...")
        headers = MetabaseService._get_headers()
        url = f"{METABASE_INTERNAL_URL}/api/database"
        payload = {
            "name": db_name,
            "engine": "presto-jdbc",
            "details": {
                "host": os.getenv("TRINO_HOST", "trino"),
                "port": int(os.getenv("TRINO_PORT", "8080")),
                "catalog": os.getenv("GRAVITINO_CATALOG", "catalog_iceberg"),
                "schema": schema_name,
                "user": os.getenv("TRINO_USER", "admin"),
                "ssl": False
            }
        }
        res = requests.post(url, json=payload, headers=headers, timeout=10)
        res.raise_for_status()
        return res.json()["id"]

    @staticmethod
    def get_or_clone_dashboard_for_tenant(tenant_id: str, trino_db_id: int):
        """Lấy dashboard đã clone cho tenant hoặc tạo bản clone mới từ Template Dashboard."""
        dash_name = f"Dashboard - {tenant_id}"
        dash = MetabaseService.get_dashboard_by_name(dash_name)
        if dash:
            return dash["id"]

        # Nếu chưa có, tiến hành clone
        print(f"[Metabase] Cloning template dashboard for tenant '{tenant_id}'...")
        headers = MetabaseService._get_headers()
        
        # 1. Lấy thông tin dashboard mẫu
        template_dash = MetabaseService.get_dashboard_by_name(TEMPLATE_DASHBOARD_NAME)
        if not template_dash:
            raise Exception("Template Dashboard not found. Setup must run first.")
        
        # Lấy chi tiết dashboard mẫu để lấy danh sách cards
        template_dash_detail_res = requests.get(f"{METABASE_INTERNAL_URL}/api/dashboard/{template_dash['id']}", headers=headers, timeout=10)
        template_dash_detail_res.raise_for_status()
        template_cards = template_dash_detail_res.json().get("dashcards", [])
        
        # 2. Clone các cards và trỏ tới Trino Database ID mới
        new_cards_payload = []
        for t_card in template_cards:
            card_info = t_card.get("card", {})
            if not card_info:
                continue
                
            # Đọc định nghĩa chi tiết của card để lấy SQL query
            card_detail_res = requests.get(f"{METABASE_INTERNAL_URL}/api/card/{card_info['id']}", headers=headers, timeout=10)
            card_detail_res.raise_for_status()
            card_detail = card_detail_res.json()
            
            # Cấu hình card mới trỏ tới Trino, hỗ trợ cả định dạng MBQL cũ và mới (MBQL v2) của Metabase
            dataset_query = card_detail.get("dataset_query", {})
            query_str = ""
            if "native" in dataset_query:
                query_str = dataset_query["native"].get("query", "")
            elif "stages" in dataset_query and len(dataset_query["stages"]) > 0:
                first_stage = dataset_query["stages"][0]
                native_data = first_stage.get("native", "")
                if isinstance(native_data, dict):
                    query_str = native_data.get("query", "")
                else:
                    query_str = native_data

            new_card_payload = {
                "name": f"[{tenant_id.upper()}] {card_detail['name']}",
                "dataset_query": {
                    "database": trino_db_id,
                    "type": "native",
                    "native": {
                        "query": query_str
                    }
                },
                "display": card_detail["display"],
                "visualization_settings": card_detail.get("visualization_settings", {})
            }
            
            new_card_res = requests.post(f"{METABASE_INTERNAL_URL}/api/card", json=new_card_payload, headers=headers, timeout=10)
            new_card_res.raise_for_status()
            new_card_id = new_card_res.json()["id"]
            
            new_cards_payload.append({
                "id": -1 - len(new_cards_payload), # Cần ID âm để thêm mới
                "card_id": new_card_id,
                "row": t_card["row"],
                "col": t_card["col"],
                "size_x": t_card["size_x"],
                "size_y": t_card["size_y"]
            })
            
        # 3. Tạo Dashboard mới cho tenant
        dash_payload = {
            "name": dash_name,
            "description": f"Analytics workspace for tenant {tenant_id}"
        }
        new_dash_res = requests.post(f"{METABASE_INTERNAL_URL}/api/dashboard", json=dash_payload, headers=headers, timeout=10)
        new_dash_res.raise_for_status()
        new_dash_id = new_dash_res.json()["id"]
        
        # 4. Thêm các cards đã clone vào dashboard mới
        cards_res = requests.put(f"{METABASE_INTERNAL_URL}/api/dashboard/{new_dash_id}/cards", json={"cards": new_cards_payload}, headers=headers, timeout=10)
        cards_res.raise_for_status()
        
        # 5. Kích hoạt embedding cho dashboard mới
        embed_payload = {"enable_embedding": True}
        embed_res = requests.put(f"{METABASE_INTERNAL_URL}/api/dashboard/{new_dash_id}", json=embed_payload, headers=headers, timeout=10)
        embed_res.raise_for_status()
        
        print(f"[Metabase] Dashboard cloned successfully for tenant '{tenant_id}' (ID: {new_dash_id})")
        return new_dash_id

    @staticmethod
    def get_tenant_embed_url(tenant_id: str, schema_name: str):
        """Thực hiện kết nối DB, clone dashboard (nếu chưa có) và sinh URL nhúng JWT."""
        # 1. Đảm bảo template đã được khởi tạo
        MetabaseService.setup_template_database_and_dashboard()
        
        # 2. Đăng ký/lấy ID Database Trino của tenant
        trino_db_id = MetabaseService.register_tenant_trino_database(tenant_id, schema_name)
        
        # 3. Clone/lấy ID Dashboard của tenant
        dash_id = MetabaseService.get_or_clone_dashboard_for_tenant(tenant_id, trino_db_id)
        
        # 4. Sinh signed JWT token cho dashboard
        payload = {
            "resource": {"dashboard": dash_id},
            "params": {},
            "exp": int(time.time()) + 3600  # Hết hạn sau 1 tiếng
        }
        
        token = jwt.encode(payload, METABASE_EMBED_SECRET, algorithm="HS256")
        embed_url = f"{METABASE_URL}/embed/dashboard/{token}#bordered=true&titled=true"
        return embed_url

    @staticmethod
    def sync_database_schema(database_id: int) -> bool:
        """Trigger Metabase to re-scan database schema immediately."""
        headers = MetabaseService._get_headers()
        url = f"{METABASE_INTERNAL_URL}/api/database/{database_id}/sync_schema"
        try:
            res = requests.post(url, headers=headers, timeout=10)
            res.raise_for_status()
            print(f"[Metabase] Successfully triggered schema sync for database ID {database_id}.")
            return True
        except Exception as e:
            print(f"[Metabase] Failed to trigger schema sync: {str(e)}")
            return False

