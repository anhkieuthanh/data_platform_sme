import os
import requests
import json
import re
import trino.dbapi as trino_api

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = os.getenv("GEMINI_API_URL", "https://generativelanguage.googleapis.com/v1beta/models").rstrip("/")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
LM_STUDIO_API_URL = os.getenv("LM_STUDIO_API_URL", "http://host.docker.internal:1234/v1").rstrip("/")
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "lmstudio")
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
    def generate_sql(prompt: str, tenant_id: str, provider: str = None, api_key: str = None, model: str = None) -> dict:
        """
        Nhận câu hỏi từ người dùng, đọc schema hiện tại của tenant và sinh ra câu lệnh SQL.
        Có thể cấu hình động provider, api_key, model truyền lên từ client.
        """
        # 1. Lấy schema hiện tại của Tenant
        schemas_info = AiService.get_tenant_schemas_and_tables(tenant_id)
        
        if not schemas_info:
            return {
                "sql": "",
                "explanation": "Không tìm thấy nguồn dữ liệu nào được kết nối cho doanh nghiệp của bạn. Vui lòng kết nối cơ sở dữ liệu hoặc Google Sheets trong mục 'Data Source Wizard' trước.",
                "suggested_chart": "table"
            }

        # Cấu hình hoạt động
        active_provider = provider.lower() if provider else AI_PROVIDER
        active_model = model if model else (LM_STUDIO_MODEL if active_provider in ["local", "lmstudio"] else (GEMINI_MODEL if active_provider == "gemini" else "llmgate"))
        active_api_key = api_key if api_key else (GEMINI_API_KEY if active_provider == "gemini" else None)

        # 2. Định dạng prompt gửi LLM
        schema_str = json.dumps(schemas_info, indent=2, ensure_ascii=False)
        system_instruction = (
            "Bạn là trợ lý phân tích dữ liệu AI tích hợp trong hệ thống Lakehouse của doanh nghiệp SME.\n"
            f"Thông tin cấu trúc bảng hiện tại của Tenant ID '{tenant_id}' (trong catalog '{GRAVITINO_CATALOG}') như sau:\n"
            f"{schema_str}\n\n"
            "Nhiệm vụ của bạn:\n"
            f"1. Chuyển đổi câu hỏi của người dùng thành câu lệnh SQL hợp lệ chạy được trên Trino (sử dụng catalog '{GRAVITINO_CATALOG}' và đúng schema, tên bảng, tên cột).\n"
            "2. Chỉ được phép truy cập các schema bắt đầu bằng 'tenant_' thuộc về tenant hiện tại.\n"
            "3. Đảm bảo cú pháp SQL tương thích với Trino. Tránh các cú pháp MySQL/PostgreSQL không tương thích (ví dụ: dùng các hàm xử lý ngày tháng của Trino như date_trunc, date, v.v.).\n"
            "4. Nếu câu hỏi của người dùng không liên quan đến dữ liệu (như chào hỏi, thời tiết, kiến thức chung...) hoặc không thể tìm thấy bảng/cột phù hợp để trả lời, hãy đặt trường 'sql' là chuỗi rỗng \"\" và giải thích lịch sự trong trường 'explanation' để hướng dẫn họ hỏi câu hỏi liên quan.\n"
            "5. Trả về câu trả lời ở định dạng JSON duy nhất, có cấu trúc như sau:\n"
            "{\n"
            '  "sql": "câu lệnh SQL Trino",\n'
            '  "explanation": "giải thích ngắn gọn bằng tiếng Việt về câu lệnh và những gì nó truy vấn",\n'
            '  "suggested_chart": "bar" hoặc "line" hoặc "pie" hoặc "table"\n'
            "}\n\n"
            "Không được thêm bất kỳ ký tự nào trước hoặc sau khối JSON đó."
        )

        if active_provider in ["local", "lmstudio"]:
            try:
                url = f"{LM_STUDIO_API_URL}/chat/completions"
                payload = {
                    "model": active_model,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": f"Câu hỏi của người dùng: {prompt}"}
                    ],
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"}
                }
                print(f"[AI-Service] Calling LM Studio API at {url} using model '{active_model}'...")
                res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=30)
                if res.status_code == 200:
                    response_data = res.json()
                    content_text = response_data['choices'][0]['message']['content'].strip()
                    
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
                else:
                    err_msg = res.text
                    try:
                        err_data = res.json()
                        if "error" in err_data:
                            err_msg = err_data["error"].get("message", err_msg)
                    except:
                        pass
                    raise Exception(f"LM Studio API trả về lỗi {res.status_code}: {err_msg}")
            except Exception as e:
                print(f"[AI-Service] LM Studio API execution failed: {str(e)}")
                raise Exception(f"Lỗi LM Studio: {str(e)}")

        elif active_provider in ["api", "llmgate"]:
            try:
                url = "https://llmgate.app/v1/chat/completions"
                headers = {"Content-Type": "application/json"}
                if active_api_key:
                    headers["Authorization"] = f"Bearer {active_api_key}"
                
                payload = {
                    "model": active_model,
                    "messages": [
                        {"role": "system", "content": system_instruction},
                        {"role": "user", "content": f"Câu hỏi của người dùng: {prompt}"}
                    ],
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"}
                }
                print(f"[AI-Service] Calling LLM Gate API at {url} using model '{active_model}'...")
                res = requests.post(url, json=payload, headers=headers, timeout=30)
                if res.status_code == 200:
                    response_data = res.json()
                    content_text = response_data['choices'][0]['message']['content'].strip()
                    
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
                else:
                    err_msg = res.text
                    try:
                        err_data = res.json()
                        if "error" in err_data:
                            err_msg = err_data["error"].get("message", err_msg)
                    except:
                        pass
                    raise Exception(f"LLM Gate API trả về lỗi {res.status_code}: {err_msg}")
            except Exception as e:
                print(f"[AI-Service] LLM Gate API execution failed: {str(e)}")
                raise Exception(f"Lỗi LLM Gate API: {str(e)}")

        elif active_provider == "gemini":
            if not active_api_key:
                raise Exception("Cấu hình API Key cho Gemini không tìm thấy.")
            try:
                url = f"{GEMINI_API_URL}/{active_model}:generateContent?key={active_api_key}"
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
                print(f"[AI-Service] Calling Gemini API using model '{active_model}'...")
                res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=20)
                if res.status_code == 200:
                    response_data = res.json()
                    content_text = response_data['candidates'][0]['content']['parts'][0]['text'].strip()
                    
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
                else:
                    raise Exception(f"Gemini API trả về lỗi {res.status_code}: {res.text}")
            except Exception as e:
                print(f"[AI-Service] Gemini API execution failed: {str(e)}")
                raise Exception(f"Lỗi Gemini API: {str(e)}")

        # 3. Ném lỗi nếu không khớp nhà cung cấp dịch vụ AI nào hoặc không có cấu hình hoạt động
        raise Exception("Không tìm thấy cấu hình nhà cung cấp dịch vụ AI (Gemini, LM Studio hoặc LLM Gate) hợp lệ hoặc kết nối AI thất bại.")

    @staticmethod
    def test_connection(provider: str, api_key: str = None, model: str = None) -> dict:
        """
        Kiểm tra kết nối tới LLM Local hoặc API.
        """
        provider = provider.lower()
        active_model = model if model else ("lmstudio" if provider in ["local", "lmstudio"] else "llmgate")
        
        # Tạo payload test gọn nhẹ
        test_payload = {
            "model": active_model,
            "messages": [
                {"role": "system", "content": "ping"}
            ],
            "max_tokens": 5,
            "temperature": 0.1
        }
        
        if provider in ["local", "lmstudio"]:
            url = f"{LM_STUDIO_API_URL}/chat/completions"
            try:
                res = requests.post(url, json=test_payload, headers={"Content-Type": "application/json"}, timeout=10)
                if res.status_code == 200:
                    return {"status": "success", "message": "Kết nối LM Studio thành công!"}
                else:
                    err_msg = res.text
                    try:
                        err_data = res.json()
                        if "error" in err_data:
                            err_msg = err_data["error"].get("message", err_msg)
                    except:
                        pass
                    raise Exception(f"LM Studio trả về lỗi {res.status_code}: {err_msg}")
            except requests.exceptions.RequestException as e:
                err_msg = f"Không thể kết nối tới LM Studio tại {url}. Chi tiết: {str(e)}"
                print(f"[AI-Service] {err_msg}")
                raise Exception(err_msg)

        elif provider in ["api", "llmgate"]:
            url = "https://llmgate.app/v1/chat/completions"
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            else:
                raise Exception("API Key không được để trống cho hình thức kết nối qua API.")
                
            try:
                res = requests.post(url, json=test_payload, headers=headers, timeout=15)
                if res.status_code == 200:
                    return {"status": "success", "message": "Kết nối tới LLM Gate API thành công!"}
                else:
                    err_msg = res.text
                    try:
                        err_data = res.json()
                        if "error" in err_data:
                            err_msg = err_data["error"].get("message", err_msg)
                    except:
                        pass
                    full_err = f"LLM Gate API trả về lỗi {res.status_code}: {err_msg}"
                    print(f"[AI-Service] {full_err}")
                    raise Exception(full_err)
            except requests.exceptions.RequestException as e:
                err_msg = f"Không thể kết nối tới LLM Gate API tại {url}. Chi tiết: {str(e)}"
                print(f"[AI-Service] {err_msg}")
                raise Exception(err_msg)

        elif provider == "gemini":
            key = api_key if api_key else GEMINI_API_KEY
            if not key:
                raise Exception("API Key không được để trống cho hình thức kết nối Gemini API.")
            url = f"{GEMINI_API_URL}/{GEMINI_MODEL}:generateContent?key={key}"
            payload = {
                "contents": [{"parts": [{"text": "ping"}]}]
            }
            try:
                res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=10)
                if res.status_code == 200:
                    return {"status": "success", "message": "Kết nối Gemini API thành công!"}
                else:
                    raise Exception(f"Gemini API trả về lỗi {res.status_code}: {res.text}")
            except Exception as e:
                raise Exception(f"Không thể kết nối tới Gemini API: {str(e)}")
        else:
            raise Exception(f"Hình thức kết nối '{provider}' không được hỗ trợ.")
        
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
        
        # Lấy schema đầu tiên tìm thấy mà có chứa bảng
        schema = None
        for s, t in schemas_info.items():
            if t:
                schema = s
                break
        
        if not schema:
            schema = list(schemas_info.keys())[0]
            
        tables = schemas_info.get(schema, {})
        if not tables:
            return {
                "sql": "",
                "explanation": "💡 Không tìm thấy bảng dữ liệu nào trong các schema đã quét được.",
                "suggested_chart": "table"
            }
            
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
            "explanation": f"💡 {explanation}",
            "suggested_chart": suggested_chart
        }
