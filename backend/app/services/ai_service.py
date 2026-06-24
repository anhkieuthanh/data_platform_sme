import os
import requests
import json
import re
import trino.dbapi as trino_api

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = os.getenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta/models").rstrip("/")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
GRAVITINO_CATALOG = os.getenv("GRAVITINO_CATALOG", "catalog_iceberg")

class AiService:
    @staticmethod
    def get_tenant_schemas_and_tables(tenant_id: str) -> dict:
        """
        Quét cấu trúc dữ liệu của tenant trong Trino:
        Trả về: { "tenant_tenant_id_dbname": { "table_name": [{"name": "col_name", "type": "col_type"}] } }
        """
        conn = None
        cursor = None
        schemas_info = {}
        catalogs = [GRAVITINO_CATALOG]
        
        for catalog in catalogs:
            try:
                conn = trino_api.connect(
                    host=TRINO_HOST,
                    port=TRINO_PORT,
                    user="admin",
                    catalog=catalog
                )
                cursor = conn.cursor()
                
                # Lấy danh sách schemas
                cursor.execute("SHOW SCHEMAS")
                schemas = [row[0] for row in cursor.fetchall() if row[0].startswith(f"tenant_{tenant_id}")]
                
                if not schemas:
                    continue
                
                for schema in schemas:
                    tables_info = {}
                    cursor.execute(f"SHOW TABLES FROM {catalog}.{schema}")
                    tables = [row[0] for row in cursor.fetchall()]
                    for table in tables:
                        cursor.execute(f"DESCRIBE {catalog}.{schema}.{table}")
                        columns = [{"name": row[0], "type": row[1]} for row in cursor.fetchall()]
                        tables_info[table] = columns
                    schemas_info[schema] = tables_info
                
                # Nếu đã lấy thành công dữ liệu từ catalog này, dừng lại
                if schemas_info:
                    print(f"[AI-Service] Successfully retrieved schema info from catalog: {catalog}")
                    break
            except Exception as e:
                print(f"[AI-Service] Failed to read from catalog '{catalog}': {str(e)}")
            finally:
                if cursor:
                    cursor.close()
                if conn:
                    conn.close()
        
        return schemas_info

    @staticmethod
    def generate_sql(prompt: str, tenant_id: str) -> dict:
        """
        Nhận câu hỏi từ người dùng, đọc schema hiện tại của tenant và sinh ra câu lệnh SQL.
        Nếu không có API Key, sử dụng cơ chế Mock Fallback thông minh.
        """
        # 1. Lấy schema hiện tại của Tenant
        schemas_info = AiService.get_tenant_schemas_and_tables(tenant_id)
        
        if not schemas_info:
            return {
                "sql": "",
                "explanation": "Không tìm thấy nguồn dữ liệu nào được kết nối cho doanh nghiệp của bạn. Vui lòng kết nối cơ sở dữ liệu hoặc Google Sheets trong mục 'Data Source Wizard' trước.",
                "suggested_chart": "table"
            }

        # 2. Kiểm tra nếu có API Key
        if GEMINI_API_KEY:
            try:
                # Định dạng prompt gửi LLM
                schema_str = json.dumps(schemas_info, indent=2, ensure_ascii=False)
                system_instruction = (
                    "Bạn là trợ lý phân tích dữ liệu AI tích hợp trong hệ thống Lakehouse của doanh nghiệp SME.\n"
                    f"Thông tin cấu trúc bảng hiện tại của Tenant ID '{tenant_id}' (trong catalog '{GRAVITINO_CATALOG}') như sau:\n"
                    f"{schema_str}\n\n"
                    "Nhiệm vụ của bạn:\n"
                    f"1. Chuyển đổi câu hỏi của người dùng thành câu lệnh SQL hợp lệ chạy được trên Trino (sử dụng catalog '{GRAVITINO_CATALOG}' và đúng schema, tên bảng, tên cột).\n"
                    "2. Chỉ được phép truy cập các schema bắt đầu bằng 'tenant_' thuộc về tenant hiện tại.\n"
                    "3. Đảm bảo cú pháp SQL tương thích với Trino. Tránh các cú pháp MySQL/PostgreSQL không tương thích (ví dụ: dùng các hàm xử lý ngày tháng của Trino như date_trunc, date, v.v.).\n"
                    "4. Trả về câu trả lời ở định dạng JSON duy nhất, có cấu trúc như sau:\n"
                    "{\n"
                    '  "sql": "câu lệnh SQL Trino",\n'
                    '  "explanation": "giải thích ngắn gọn bằng tiếng Việt về câu lệnh và những gì nó truy vấn",\n'
                    '  "suggested_chart": "bar" hoặc "line" hoặc "pie" hoặc "table"\n'
                    "}\n\n"
                    "Không được thêm bất kỳ ký tự nào trước hoặc sau khối JSON đó."
                )
                
                url = f"{GEMINI_API_URL}/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
                payload = {
                    "contents": [{
                        "parts": [
                            {"text": system_instruction},
                            {"text": f"Câu hỏi của người dùng: {prompt}"}
                        ]
                    }],
                    "generationConfig": {
                        "responseMimeType": "application/json"
                    }
                }
                
                res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=20)
                if res.status_code == 200:
                    response_data = res.json()
                    content_text = response_data['candidates'][0]['content']['parts'][0]['text']
                    
                    # Dọn dẹp markdown block nếu LLM trả về thừa
                    content_text = content_text.strip()
                    if content_text.startswith("```json"):
                        content_text = content_text[7:]
                    if content_text.endswith("```"):
                        content_text = content_text[:-3]
                    content_text = content_text.strip()
                    
                    result = json.loads(content_text)
                    return {
                        "sql": result.get("sql", "").strip(),
                        "explanation": result.get("explanation", "").strip(),
                        "suggested_chart": result.get("suggested_chart", "table").strip().lower()
                    }
            except Exception as e:
                print(f"[AI-Service] Gemini API execution failed, falling back to rule-based mock: {str(e)}")
                # Tiếp tục chạy fallback bên dưới nếu API lỗi
        
        # 3. MOCK FALLBACK (Cơ chế sinh mẫu dựa trên Schema thật)
        return AiService._generate_mock_fallback(prompt, schemas_info)

    @staticmethod
    def _generate_mock_fallback(prompt: str, schemas_info: dict) -> dict:
        """
        Cơ chế sinh SQL và phản hồi thông minh khi không có API Key.
        Tự động phân tích các bảng và cột thực tế của tenant để sinh SQL đúng cú pháp.
        """
        # Chuẩn hóa prompt để nhận diện ý định
        p_clean = prompt.lower()
        
        # Lấy schema đầu tiên tìm thấy
        schema = list(schemas_info.keys())[0]
        tables = schemas_info[schema]
        
        # Tìm bảng phù hợp dựa trên từ khóa hoặc lấy bảng đầu tiên
        target_table = None
        for t_name in tables.keys():
            if "order" in t_name or "don_hang" in t_name or "sale" in t_name or "doanh_thu" in t_name:
                target_table = t_name
                break
        if not target_table:
            for t_name in tables.keys():
                if "customer" in t_name or "khach_hang" in t_name or "user" in t_name:
                    target_table = t_name
                    break
        if not target_table:
            target_table = list(tables.keys())[0]
            
        columns = tables[target_table]
        col_names = [c["name"] for c in columns]
        
        # Nhận diện các kiểu cột
        num_col = None
        time_col = None
        group_col = None
        
        for c in columns:
            name = c["name"].lower()
            type_str = c["type"].lower()
            
            # Numeric metrics
            if not num_col and ("amount" in name or "price" in name or "revenue" in name or "total" in name or "quantity" in name or "sum" in name or type_str in ["double", "integer", "bigint", "real"]):
                num_col = c["name"]
            
            # Time column
            if not time_col and ("date" in name or "time" in name or "created" in name or type_str in ["timestamp", "date"]):
                time_col = c["name"]
                
            # Dimension column to group by
            if not group_col and name != num_col and name != time_col and ("category" in name or "status" in name or "type" in name or "name" in name or "role" in name or "city" in name or type_str == "varchar"):
                group_col = c["name"]

        # Thiết lập các cột fallback mặc định nếu không tìm thấy
        if not num_col:
            num_col = col_names[0]
        if not group_col:
            group_col = col_names[1] if len(col_names) > 1 else col_names[0]

        # 4. Sinh truy vấn dựa trên ý định
        
        # A. Phân tích theo thời gian / tăng trưởng / xu hướng
        if any(kw in p_clean for kw in ["thời gian", "thoi gian", "ngày", "tháng", "trend", "growth", "tăng trưởng", "theo ngay", "theo thang"]):
            if time_col:
                metric = f'SUM("{num_col}")' if num_col and num_col != time_col else 'COUNT(*)'
                sql = f'SELECT date_trunc(\'day\', CAST("{time_col}" AS TIMESTAMP)) as order_date, {metric} as metric_value FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" GROUP BY 1 ORDER BY 1 LIMIT 30'
                explanation = f"Truy vấn theo dõi xu hướng phân bổ theo ngày dựa trên trường `{time_col}` từ bảng `{target_table}`."
                suggested_chart = "line"
            else:
                sql = f'SELECT "{group_col}", COUNT(*) as count_val FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" GROUP BY "{group_col}" ORDER BY count_val DESC'
                explanation = f"Không tìm thấy cột ngày tháng. Truy vấn thống kê số lượng phân bổ theo `{group_col}` từ bảng `{target_table}`."
                suggested_chart = "bar"
                
        # B. Phân tích doanh thu / tính tổng giá trị (không phân bổ theo thời gian)
        elif any(kw in p_clean for kw in ["doanh thu", "doanh_thu", "tổng", "tong", "revenue", "sum", "sales", "giá trị"]):
            if num_col:
                if group_col and group_col != num_col:
                    sql = f'SELECT "{group_col}", SUM("{num_col}") as total_value FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" GROUP BY "{group_col}" ORDER BY total_value DESC LIMIT 10'
                    explanation = f"Truy vấn tính tổng giá trị của `{num_col}` nhóm theo `{group_col}` từ bảng `{target_table}`."
                    suggested_chart = "bar"
                else:
                    sql = f'SELECT SUM("{num_col}") as total_value FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}"'
                    explanation = f"Truy vấn tính tổng giá trị của `{num_col}` từ bảng `{target_table}`."
                    suggested_chart = "table"
            else:
                sql = f'SELECT COUNT(*) as total_rows FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}"'
                explanation = f"Truy vấn đếm tổng số bản ghi trong bảng `{target_table}`."
                suggested_chart = "table"
                
        # C. Liệt kê danh sách / chi tiết
        elif any(kw in p_clean for kw in ["danh sách", "danh sach", "chi tiết", "chi tiet", "list", "show", "hiển thị"]):
            selected_cols = ", ".join([f'"{c}"' for c in col_names[:5]])
            sql = f'SELECT {selected_cols} FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" LIMIT 20'
            explanation = f"Truy vấn liệt kê 20 bản ghi chi tiết đầu tiên từ bảng `{target_table}`."
            suggested_chart = "table"
            
        # D. Mặc định (Đếm hoặc phân phối cơ bản)
        else:
            if group_col:
                sql = f'SELECT "{group_col}", COUNT(*) as row_count FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" GROUP BY "{group_col}" ORDER BY row_count DESC LIMIT 10'
                explanation = f"Truy vấn thống kê phân phối số lượng dòng dữ liệu theo thuộc tính `{group_col}` từ bảng `{target_table}`."
                suggested_chart = "pie"
            else:
                sql = f'SELECT * FROM "{GRAVITINO_CATALOG}".{schema}."{target_table}" LIMIT 10'
                explanation = f"Truy vấn lấy 10 dòng mẫu từ bảng `{target_table}`."
                suggested_chart = "table"

        return {
            "sql": sql,
            "explanation": f"💡 (Chế độ Demo local) {explanation}",
            "suggested_chart": suggested_chart
        }
