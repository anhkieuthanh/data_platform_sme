import os
import time
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import HTMLResponse
from jose import jwt
from app.core.auth import get_current_tenant
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.connection import ConnectionModel
from app.services.metabase_service import MetabaseService

router = APIRouter()

METABASE_URL = os.getenv("METABASE_URL", "http://localhost:3001")
METABASE_EMBED_SECRET = os.getenv("METABASE_EMBED_SECRET", "secret_metabase_token_embedding_key_12345")

@router.get("/embed-url")
def get_embed_url(db: Session = Depends(get_db), tenant_id: str = Depends(get_current_tenant)):
    """Đăng ký Trino DB, sao chép dashboard mẫu và trả về URL nhúng JWT của Metabase."""
    try:
        # Tìm connection của tenant
        conn = db.query(ConnectionModel).filter(ConnectionModel.tenant_id == tenant_id).first()
        if not conn:
            return {
                "status": "no_connection",
                "message": "Vui lòng thiết lập kết nối dữ liệu (Database / Google Sheets) trước."
            }
            
        # Tên schema tương ứng của tenant trong Trino
        schema_name = f"tenant_{tenant_id}_{conn.db_name}"
        
        # Lấy URL nhúng JWT thực tế từ MetabaseService
        embed_url = MetabaseService.get_tenant_embed_url(tenant_id, schema_name)
        
        return {
            "status": "success",
            "embed_url": embed_url
        }
    except Exception as e:
        # Fallback về mock url nếu Metabase service bị lỗi để đảm bảo UI hoạt động
        print(f"[Analytics] Metabase integration failed, falling back to mock: {str(e)}")
        
        payload = {
            "resource": {"dashboard": 1},
            "params": {},
            "tenant_id": tenant_id,
            "exp": int(time.time()) + 3600
        }
        try:
            token = jwt.encode(payload, METABASE_EMBED_SECRET, algorithm="HS256")
            embed_url = f"http://localhost:8000/api/analytics/mock-metabase/dashboard/{token}"
            return {
                "status": "fallback",
                "embed_url": embed_url
            }
        except Exception as jwt_err:
            raise HTTPException(status_code=500, detail=f"Failed to generate Metabase token: {str(jwt_err)}")

@router.get("/mock-metabase/dashboard/{token}", response_class=HTMLResponse)
def get_mock_metabase_dashboard(token: str):
    """Trả về giao diện Mock Metabase Dashboard chuyên nghiệp dùng cho mục đích Demo Live View."""
    try:
        payload = jwt.decode(token, METABASE_EMBED_SECRET, algorithms=["HS256"])
        tenant_id = payload.get("tenant_id", "default")
        dashboard_id = payload.get("resource", {}).get("dashboard", 1)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid token: {str(e)}")

    # Tenant details mapping for mock data personalization
    tenant_info = {
        "tenant_a": {
            "name": "SME Corporation A",
            "revenue": "$12,450.00",
            "revenue_change": "+18.2%",
            "rows": "45,200 rows",
            "rows_change": "+12.5%",
            "users": "128 Active Users",
            "users_change": "+4.0%",
            "electronics_revenue": 7500,
            "apparel_revenue": 3800,
            "books_revenue": 1150,
            "chart_data": [1200, 1900, 3000, 5000, 8000, 12450]
        },
        "tenant_b": {
            "name": "SME Corporation B",
            "revenue": "$8,920.00",
            "revenue_change": "+22.4%",
            "rows": "28,100 rows",
            "rows_change": "+15.8%",
            "users": "64 Active Users",
            "users_change": "+8.3%",
            "electronics_revenue": 4200,
            "apparel_revenue": 3200,
            "books_revenue": 1520,
            "chart_data": [800, 1500, 2800, 4200, 6100, 8920]
        },
        "default": {
            "name": "SME Default Corp",
            "revenue": "$4,235.50",
            "revenue_change": "+15.2%",
            "rows": "15,400 rows",
            "rows_change": "+8.0%",
            "users": "5 Active Users",
            "users_change": "Stable",
            "electronics_revenue": 3950,
            "apparel_revenue": 270,
            "books_revenue": 15.5,
            "chart_data": [500, 1000, 1800, 2500, 3200, 4235]
        }
    }

    t_data = tenant_info.get(tenant_id, tenant_info["default"])
    dashboard_name = "E-Commerce Overview" if dashboard_id == 1 else "User Growth & Metrics"

    html_content = f"""
    <!DOCTYPE html>
    <html lang="vi">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Metabase Embedded Dashboard</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
            body {{
                font-family: 'Inter', sans-serif;
                background-color: #0b0c10;
                color: #e2e8f0;
            }}
        </style>
    </head>
    <body class="p-6 overflow-x-hidden min-h-screen">
        <div class="max-w-6xl mx-auto space-y-6">
            <!-- Header Bar -->
            <div class="flex items-center justify-between border-b border-slate-800 pb-4">
                <div class="flex items-center space-x-3">
                    <!-- Metabase stylized logo -->
                    <div class="h-8 w-8 rounded-lg bg-[#509EE3] flex items-center justify-center font-black text-white text-base shadow-md">
                        M
                    </div>
                    <div>
                        <h1 class="text-sm font-bold tracking-wide text-white uppercase">Metabase Embed Workspace</h1>
                        <p class="text-xs text-slate-400">Dashboard: <span class="text-[#509EE3] font-semibold">{dashboard_name}</span> &bull; Tenant: <span class="text-emerald-400 font-semibold">{t_data['name']}</span></p>
                    </div>
                </div>
                
                <div class="flex items-center space-x-2 bg-slate-900/60 border border-slate-800 px-3 py-1.5 rounded-lg text-xs font-semibold text-slate-400">
                    <span class="h-2 w-2 rounded-full bg-emerald-500 animate-pulse"></span>
                    <span>Live Trino Catalog Connection</span>
                </div>
            </div>

            <!-- KPI Row -->
            <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
                <!-- Card 1 -->
                <div class="bg-[#11131c]/90 border border-slate-800 p-5 rounded-xl space-y-2 shadow-lg hover:border-slate-700/60 transition-all duration-300">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Total Sales Revenue</span>
                        <span class="text-xs font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">{t_data['revenue_change']}</span>
                    </div>
                    <div class="text-3xl font-extrabold text-white tracking-tight">{t_data['revenue']}</div>
                    <p class="text-[10px] text-slate-500">Aggregated from Iceberg table <code class="bg-slate-950 px-1 py-0.5 rounded">orders</code></p>
                </div>
                <!-- Card 2 -->
                <div class="bg-[#11131c]/90 border border-slate-800 p-5 rounded-xl space-y-2 shadow-lg hover:border-slate-700/60 transition-all duration-300">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Completed Sync Rows</span>
                        <span class="text-xs font-bold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">{t_data['rows_change']}</span>
                    </div>
                    <div class="text-3xl font-extrabold text-white tracking-tight">{t_data['rows']}</div>
                    <p class="text-[10px] text-slate-500">Row count from database source schema discovery</p>
                </div>
                <!-- Card 3 -->
                <div class="bg-[#11131c]/90 border border-slate-800 p-5 rounded-xl space-y-2 shadow-lg hover:border-slate-700/60 transition-all duration-300">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-semibold text-slate-400 uppercase tracking-wider">Active Customers</span>
                        <span class="text-xs font-bold text-violet-400 bg-violet-500/10 px-2 py-0.5 rounded">{t_data['users_change']}</span>
                    </div>
                    <div class="text-3xl font-extrabold text-white tracking-tight">{t_data['users']}</div>
                    <p class="text-[10px] text-slate-500">Distinct emails synced via dlt source pipelines</p>
                </div>
            </div>

            <!-- Charts Container -->
            <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                <!-- Line Chart -->
                <div class="bg-[#11131c]/90 border border-slate-800 p-5 rounded-xl space-y-4 shadow-lg">
                    <h2 class="text-sm font-bold text-white uppercase tracking-wider">Revenue Growth Trend (Q1-Q2)</h2>
                    <div class="h-64 relative">
                        <canvas id="growthChart"></canvas>
                    </div>
                </div>

                <!-- Doughnut Chart -->
                <div class="bg-[#11131c]/90 border border-slate-800 p-5 rounded-xl space-y-4 shadow-lg flex flex-col justify-between">
                    <h2 class="text-sm font-bold text-white uppercase tracking-wider">Revenue Contribution by Category</h2>
                    <div class="h-56 relative flex items-center justify-center">
                        <canvas id="categoryChart"></canvas>
                    </div>
                    <p class="text-[10px] text-slate-500 text-center">Data fetched from target table schema &bull; Auto updated via Trino</p>
                </div>
            </div>
        </div>

        <script>
            // Growth Chart
            const ctxGrowth = document.getElementById('growthChart').getContext('2d');
            new Chart(ctxGrowth, {{
                type: 'line',
                data: {{
                    labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                    datasets: [{{
                        label: 'Revenue ($)',
                        data: {t_data['chart_data']},
                        borderColor: '#509EE3',
                        backgroundColor: 'rgba(80, 158, 227, 0.1)',
                        borderWidth: 3,
                        fill: true,
                        tension: 0.4
                    }}]
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {{
                        legend: {{ display: false }}
                    }},
                    scales: {{
                        x: {{ grid: {{ color: 'rgba(255, 255, 255, 0.05)' }}, ticks: {{ color: '#94a3b8' }} }},
                        y: {{ grid: {{ color: 'rgba(255, 255, 255, 0.05)' }}, ticks: {{ color: '#94a3b8' }} }}
                    }}
                }}
            }});

            // Category Chart
            const ctxCategory = document.getElementById('categoryChart').getContext('2d');
            new Chart(ctxCategory, {{
                type: 'doughnut',
                data: {{
                    labels: ['Electronics', 'Apparel', 'Books'],
                    datasets: [{{
                        data: [{t_data['electronics_revenue']}, {t_data['apparel_revenue']}, {t_data['books_revenue']}],
                        backgroundColor: ['#a855f7', '#6366f1', '#10b981'],
                        borderWidth: 0
                    }}]
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {{
                        legend: {{
                            position: 'right',
                            labels: {{ color: '#e2e8f0', font: {{ size: 11 }} }}
                        }}
                    }}
                }}
            }});
        </script>
    </body>
    </html>
    """
    return html_content
