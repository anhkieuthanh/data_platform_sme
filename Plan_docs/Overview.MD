1. Tầng Control Plane (Cổng điều khiển & Quản trị)
Đây là phần "mặt tiền" mà khách hàng SME sẽ thao tác trực tiếp, cũng là nơi đội Dev của bạn sẽ dồn nhiều công sức code nhất.

Frontend (Giao diện người dùng): Svelte. Kết hợp với Vite, Svelte là một lựa chọn cực kỳ sáng giá để xây dựng các panel quản lý (như danh mục Data Source, danh sách IAM) vì nó rất nhẹ, render nhanh và thiết kế state management đơn giản.

Backend (API Server): FastAPI (Python). Lựa chọn số 1 hiện nay. Nó xử lý bất đồng bộ (async) cực tốt, có sẵn Swagger UI để test API, và quan trọng nhất là "nói chung ngôn ngữ Python" với các thư viện Data phía dưới.

Quản lý định danh & Phân quyền (IAM/SSO): Keycloak. FastAPI backend sẽ tương tác với Keycloak thông qua Keycloak Admin REST API để tự động cấp phát tài khoản (Provision Users), gán Role (Admin, Analyst, Marketing) và cho phép người dùng đăng nhập một lần (SSO) thẳng vào các công cụ báo cáo mà không cần nhớ nhiều mật khẩu.

2. Tầng Data Pipeline & Vận hành (Ingestion & Orchestration)
Khám phá & Thu thập dữ liệu (Ingestion): dlt (data load tool). Thư viện Python này sẽ được gọi trực tiếp từ FastAPI để kiểm tra kết nối (Test Connection) và tự động quét cấu trúc bảng (Schema Discovery) từ các nguồn như PostgreSQL.

Điều phối & Lập lịch (Orchestration): Dagster. Hoạt động như một "nhạc trưởng".

Quản lý Cấu hình (Configuration Management): GitOps. Khi user click "Bắt đầu nạp dữ liệu" trên giao diện, Backend FastAPI có thể sinh ra các file cấu hình YAML, đẩy vào một GitOps Repository. Dagster sẽ tự động đọc cấu hình này để tạo luồng chạy định kỳ (Hourly/Daily).

3. Tầng Lakehouse & Tính toán (Storage & Compute)
Lưu trữ cốt lõi (Storage): SeaweedFS (bật S3 Gateway). Xử lý ưu việt các file nhỏ, hiệu năng cao. 

Định dạng dữ liệu (Table Format): Apache Iceberg.

Quản lý Siêu dữ liệu (Catalog): Apache Gravitino. Nơi đăng ký cấu trúc bảng, kết nối trực tiếp với Storage.

Động cơ Truy vấn (Query Engine): Trino. Đóng vai trò là SQL Catalog Engine, kết nối với Gravitino để truy vấn dữ liệu từ SeaweedFS với tốc độ cao.

4. Tầng Tiêu thụ Dữ liệu (Consumption & Monitoring)
Trực quan hóa (BI): Metabase. Giao diện thân thiện nhất cho dân kinh doanh, tích hợp SSO hoàn hảo với Keycloak.

Giám sát Hệ thống (Health/Status): Có thể sử dụng hệ thống API của chính Dagster và các container để FastAPI gọi và trả về một panel trạng thái (CPU/RAM, luồng chạy thành công/thất bại) ngay trên màn hình Dashboard của admin.