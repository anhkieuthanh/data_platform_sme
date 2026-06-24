import os
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from typing import List, Dict, Any
import trino.dbapi as trino_api
from app.core.auth import get_current_tenant
from app.services.ai_service import AiService
from app.core.limiter import limiter

router = APIRouter()

TRINO_HOST = os.getenv("TRINO_HOST", "trino")
TRINO_PORT = int(os.getenv("TRINO_PORT", "8080"))

class QueryPayload(BaseModel):
    prompt: str
    provider: str = None
    api_key: str = None
    model: str = None

class TestConnectionPayload(BaseModel):
    provider: str
    api_key: str = None
    model: str = None

class ExecutePayload(BaseModel):
    sql: str

@router.post("/test-connection")
def test_ai_connection(payload: TestConnectionPayload):
    """API kiểm tra kết nối tới LLM Local hoặc API."""
    try:
        result = AiService.test_connection(
            provider=payload.provider,
            api_key=payload.api_key,
            model=payload.model
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/query")
@limiter.limit("15/minute")
def query_ai(request: Request, payload: QueryPayload, tenant_id: str = Depends(get_current_tenant)):
    """API sinh câu lệnh SQL từ câu hỏi tiếng Việt của người dùng."""
    if not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="Câu hỏi không được để trống.")
    
    try:
        result = AiService.generate_sql(
            prompt=payload.prompt,
            tenant_id=tenant_id,
            provider=payload.provider,
            api_key=payload.api_key,
            model=payload.model
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi xử lý AI: {str(e)}")

@router.post("/execute")
@limiter.limit("20/minute")
def execute_ai_query(request: Request, payload: ExecutePayload, tenant_id: str = Depends(get_current_tenant)):
    """API thực thi câu lệnh SQL do AI sinh ra một cách an toàn trên Trino."""
    sql_query = payload.sql.strip()
    if not sql_query:
        raise HTTPException(status_code=400, detail="Câu lệnh SQL không được để trống.")
        
    # --- KIỂM TRA BẢO MẬT MULTI-TENANCY ---
    # 1. Câu lệnh bắt buộc phải đề cập đến schema của tenant
    expected_schema_prefix = f"tenant_{tenant_id}"
    if expected_schema_prefix not in sql_query:
        raise HTTPException(
            status_code=403,
            detail=f"Bị từ chối truy cập: Truy vấn phải trỏ trực tiếp tới schema doanh nghiệp của bạn ({expected_schema_prefix})."
        )
        
    # 2. Ngăn chặn truy cập chéo giữa các tenant
    # Tìm tất cả các từ bắt đầu bằng tenant_ và kiểm tra xem có thuộc tenant hiện tại không
    tenant_schemas = re.findall(r"\btenant_([a-zA-Z0-9_-]+)", sql_query)
    for schema_match in tenant_schemas:
        if not (schema_match.startswith(tenant_id) or schema_match == tenant_id):
            raise HTTPException(
                status_code=403,
                detail="Bị từ chối truy cập: Bạn không có quyền truy vấn dữ liệu của tenant khác."
            )
            
    # 3. Ngăn chặn các câu lệnh sửa đổi dữ liệu (DML/DDL) để đảm bảo tính toàn vẹn của Lakehouse
    forbidden_keywords = ["drop", "delete", "insert", "update", "alter", "truncate", "create", "grant", "revoke"]
    sql_lower = sql_query.lower()
    for kw in forbidden_keywords:
        # Sử dụng word boundaries để tránh chặn các cột như 'created_at'
        if re.search(r"\b" + kw + r"\b", sql_lower):
            raise HTTPException(
                status_code=400,
                detail=f"Cảnh báo bảo mật: Chỉ cho phép thực hiện các câu lệnh đọc dữ liệu (SELECT). Không được dùng từ khóa '{kw.upper()}'."
            )

    # --- THỰC THI TRÊN TRINO ---
    conn = None
    cursor = None
    GRAVITINO_CATALOG = os.getenv("GRAVITINO_CATALOG", "catalog_iceberg")
    catalogs = [GRAVITINO_CATALOG]
    last_error = None
    
    for catalog in catalogs:
        try:
            conn = trino_api.connect(
                host=TRINO_HOST,
                port=TRINO_PORT,
                user="admin",
                catalog=catalog
            )
            cursor = conn.cursor()
            cursor.execute(sql_query)
            rows = cursor.fetchall()
            
            # Trích xuất tên cột từ mô tả cursor
            columns = [desc[0] for desc in cursor.description]
            
            return {
                "columns": columns,
                "rows": rows
            }
        except Exception as e:
            last_error = str(e)
            print(f"[AI-Execute] Executing on catalog '{catalog}' failed: {last_error}")
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
                
    raise HTTPException(
        status_code=500,
        detail=f"Lỗi thực thi truy vấn Trino: {last_error}"
    )
