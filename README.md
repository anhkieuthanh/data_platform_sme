# 🌐 Enterprise Multi-tenant Data Lakehouse Platform (README)

Chào mừng bạn đến với **Data Platform** – một nền tảng Data Lakehouse hiện đại hỗ trợ Multi-tenant (đa khách hàng), được xây dựng để cung cấp giải pháp trọn gói từ tích hợp dữ liệu, biến đổi dữ liệu, phân tích BI, cảnh báo tự động cho đến trợ lý trí tuệ nhân tạo **AI Co-Pilot** hỏi đáp dữ liệu bằng tiếng Việt.

---

## 🏗️ Kiến Trúc Hệ Thống (Architecture & Tech Stack)

### Sơ đồ luồng dữ liệu (Data Pipeline Architecture)

```mermaid
graph TD
    subgraph Data Sources [Cơ sở dữ liệu Nguồn]
        postgres_src[(PostgreSQL)]
        mysql_src[(MySQL)]
        gsheets[Google Sheets]
    end

    subgraph Orchestration [Điều phối & Nạp dữ liệu]
        dagster[Dagster Pipelines]
    end

    subgraph Storage [Vùng lưu trữ Lakehouse]
        s3[(SeaweedFS S3)]
        parquet[Iceberg / Parquet Files]
        gravitino[Apache Gravitino Catalog]
    end

    subgraph Query_Engine [Động cơ truy vấn]
        trino[Trino Query Engine]
    end

    subgraph Transformation [Biến đổi dữ liệu]
        dbt[dbt Models]
    end

    subgraph Presentation [Phân tích & Trực quan hóa]
        metabase[Metabase Dashboard]
        ai_copilot[AI Co-Pilot]
    end

    subgraph UI [Giao diện Người dùng]
        svelte[Svelte Frontend]
    end

    subgraph Identity [Bảo mật & IAM]
        keycloak[Keycloak SSO]
    end

    %% Data Flow Connections
    postgres_src --> dagster
    mysql_src --> dagster
    gsheets --> dagster

    dagster -->|Ghi dữ liệu Iceberg| s3
    s3 -->|Lưu trữ file Parquet| parquet
    parquet -.->|Siêu dữ liệu| gravitino
    gravitino -.->|Đồng bộ catalog| trino
    s3 -.->|Quét dữ liệu| trino

    trino -->|Thực thi truy vấn SQL| dbt
    dbt -->|Biến đổi dữ liệu & tạo bảng/view| trino

    trino -->|Cung cấp dữ liệu| metabase
    trino -->|Cung cấp dữ liệu| ai_copilot
    
    metabase -->|Nhúng Dashboard| svelte
    ai_copilot -->|Trò chuyện trực quan| svelte
    
    keycloak -.->|Xác thực người dùng| svelte
    keycloak -.->|Phân quyền theo tenant| svelte

    style UI fill:#6366f1,stroke:#4f46e5,stroke-width:2px,color:#fff
    style Storage fill:#0f172a,stroke:#334155,stroke-width:2px,color:#fff
    style Query_Engine fill:#0284c7,stroke:#0369a1,stroke-width:2px,color:#fff
    style Identity fill:#e11d48,stroke:#be123c,stroke-width:2px,color:#fff
```

### Các thành phần cốt lõi:

*   **Frontend Interface:** Svelte (Vite + TypeScript + TailwindCSS) cung cấp giao diện trực quan, phản hồi nhanh và hiện đại.
*   **API Control Plane:** FastAPI (Python) quản lý logic kết nối, xác thực và điều phối toàn bộ tài nguyên.
*   **Metadata Catalog:** **Apache Gravitino** quản lý thống nhất siêu dữ liệu (metadata) của Lakehouse.
*   **Query Engine:** **Trino (PrestoSQL)** thực hiện các truy vấn phân tích SQL tốc độ cao trực tiếp trên vùng lưu trữ.
*   **Object Storage (Data Lake):** **SeaweedFS S3 Gateway** lưu trữ các tập tin định dạng Parquet/Iceberg trong bucket `lakehouse`.
*   **Workflow Orchestration:** **Dagster** lập lịch và điều phối các Ingestion Pipeline (đồng bộ dữ liệu).
*   **Data Transformation:** **dbt (Data Build Tool)** biên dịch và chạy các mô hình biến đổi dữ liệu (staging, marts).
*   **BI & Dashboards:** **Metabase** hỗ trợ tạo lập và nhúng các báo cáo trực quan hóa (embed interactive dashboards).
*   **Identity & Access Control (SSO/IAM):** **Keycloak** (OIDC) quản lý người dùng, phân quyền truy cập theo tenant.
*   **Metadata DB & Cache:** PostgreSQL (CSDL lưu trữ thông tin hệ thống) và Redis (bộ nhớ đệm).

---

## 🚦 Danh Sách Cổng Dịch Vụ (Port Mappings)

Khi khởi chạy hệ thống bằng Docker Compose, các dịch vụ sẽ hoạt động trên các cổng sau:

| Dịch vụ | Địa chỉ Local | Container Name | Vai trò |
| :--- | :--- | :--- | :--- |
| **Frontend** | `http://localhost:5173` (hoặc `5174`) | - | Giao diện điều khiển chính |
| **Backend API** | `http://localhost:8000` | `dp-backend` | API Control Plane |
| **Trino Engine** | `http://localhost:8060` | `dp-trino` | Công cụ truy vấn SQL phân tán |
| **Apache Gravitino** | `http://localhost:8090` | `dp-gravitino` | Unified Metadata Catalog |
| **SeaweedFS S3** | `http://localhost:8333` | `dp-seaweedfs` | Kho lưu trữ Object Storage |
| **Dagster Web** | `http://localhost:3000` | `dp-dagster-webserver` | Giao diện quản lý Pipeline |
| **Metabase BI** | `http://localhost:3001` | `dp-metabase` | Báo cáo & Dashboard phân tích |
| **Keycloak SSO** | `http://localhost:8080` | `dp-keycloak` | Xác thực & Phân quyền |
| **PostgreSQL** | `http://localhost:5435` | `dp-postgres` | Cơ sở dữ liệu hệ thống |
| **Redis** | `http://localhost:6379` | `dp-redis` | Bộ nhớ đệm (Cache) |

---

## 🌟 Các Tính Năng Hiện Tại Của Hệ Thống

### 1. Tích Hợp Dữ Liệu Tự Động (Data Ingestion & Wizard)
*   **Kết nối đa nguồn:** Cho phép kết nối động tới các nguồn dữ liệu như PostgreSQL, MySQL, Google Sheets,...
*   **Khám phá cấu trúc (Schema Discovery):** Tự động quét và liệt kê các bảng hiện có từ cơ sở dữ liệu nguồn.
*   **Đồng bộ Lakehouse:** Kích hoạt các Ingestion Run tự động chuyển đổi dữ liệu từ nguồn vào Data Lake dưới dạng bảng Iceberg lưu trữ tại SeaweedFS S3.

### 2. Biến Đổi Dữ Liệu Động (dbt Analytics Transformation)
*   **Quản lý dbt cho từng Tenant:** Tự động tạo thư mục dự án dbt độc lập cho mỗi khách hàng (chứa file `dbt_project.yml`, `profiles.yml` riêng).
*   **Trình viết Model SQL:** Giao diện cho phép tạo và quản lý các dbt SQL model trực tiếp trên nền tảng Web.
*   **Chạy dbt linh hoạt:** 
    *   Hỗ trợ chạy toàn bộ dự án dbt.
    *   Hỗ trợ **chạy đơn lẻ từng model** thông qua nút **Play** trên giao diện (sử dụng cờ `--select <model_name>`).
*   **Trình biên dịch SQL:** Xem câu lệnh SQL được dbt biên dịch (compile) trực tiếp trước khi gửi xuống Trino.

### 3. Trợ Lý Trí Tuệ Nhân Tạo AI Co-Pilot (Text-to-SQL & Chart)
*   **Hỏi đáp tiếng Việt:** Nhận câu hỏi ngôn ngữ tự nhiên bằng tiếng Việt từ người dùng và dịch sang câu lệnh Trino SQL chuẩn dựa trên cấu trúc bảng thực tế của tenant.
*   **Đa dạng kết nối AI (Dual Provider Mode):**
    *   **Google Gemini API:** Truy vấn thông qua API đám mây tốc độ cao.
    *   **Local LLM (LM Studio / LLM Gate):** Hoạt động ngoại tuyến (offline) hoặc kết nối qua gateway riêng (`https://llmgate.app/v1`), bảo vệ dữ liệu nội bộ tối đa.
*   **Bảng điều khiển kết nối (Settings Panel):** Cho phép người dùng chọn nhà cung cấp AI, nhập URL/API Key và kiểm tra kết nối ("Test Connection"). Cửa sổ chat chỉ được mở khóa khi kết nối kiểm tra thành công.
*   **Bảo mật dữ liệu Multi-tenancy:** Hệ thống phân tích cú pháp (parser) câu lệnh SQL trước khi thực thi để ngăn chặn hành vi rò rỉ dữ liệu hoặc tấn công SQL Injection chéo giữa các Tenant.
*   **Tự động vẽ biểu đồ:** Nhận diện dữ liệu kết quả và đề xuất hiển thị dưới dạng biểu đồ động (Cột, Đường, Tròn,...) ngay trong ô chat.

### 4. Báo Cáo Nhúng Thông Minh (Embedded Metabase Analytics)
*   Tích hợp trực tiếp các dashboard phân tích tương tác của Metabase vào không gian làm việc của Workspace.
*   Sử dụng cơ chế **Interactive Embedding** an toàn với chữ ký bảo mật token từ API Backend, đảm bảo người dùng chỉ xem được dữ liệu thuộc quyền quản lý của Tenant của họ.

### 5. Cảnh Báo Ngưỡng Dữ Liệu Tự Động (Telemetry & Real-time Alerts)
*   Cho phép thiết lập các quy tắc cảnh báo (Alert Rules) dựa trên ngưỡng dữ liệu (ví dụ: phát hiện lượng đơn hàng giảm đột ngột, doanh thu bất thường).
*   Tự động gửi thông tin cảnh báo trực tiếp về nhóm **Telegram** cấu hình sẵn thông qua Telegram Bot API.

### 6. Giám Sát Hệ Thống Real-time (System Monitor)
*   Giao diện theo dõi chi tiết trạng thái hoạt động của các Data Connection và Ingestion Pipeline.
*   Hiển thị chi tiết thời gian chạy, khối lượng dữ liệu đã đồng bộ (số dòng - Records Count, dung lượng - Bytes Synced) và lịch sử log lỗi nếu quá trình đồng bộ thất bại.

### 7. Quản Lý Thành Viên & SSO (Keycloak User Management)
*   Xác thực người dùng tập trung bằng giao thức OIDC/OAuth2 qua Keycloak.
*   Trang quản lý thành viên nội bộ cho phép Workspace Admin:
    *   Mời thành viên mới gia nhập không gian làm việc của Tenant.
    *   Cấp quyền và thay đổi vai trò (Admin, Analyst, Viewer).
    *   Thu hồi quyền truy cập (Revoke Access) của thành viên.
    *   Dữ liệu thành viên được lưu trữ bền vững (persist) qua phiên làm việc nhờ bộ nhớ lưu trữ trình duyệt (`localStorage`).

---

## 🚀 Hướng Dẫn Khởi Chạy Nhanh (Quick Start)

### 1. Khởi động hạ tầng Docker
Tại thư mục gốc của dự án, sao chép file cấu hình môi trường và khởi chạy các container:
```bash
cp .env.example .env
docker compose up -d
```

### 2. Khởi chạy Giao diện Frontend
```bash
cd frontend
npm install
npm run dev
```
Trang quản trị sẽ khả dụng tại địa chỉ: `http://localhost:5173` (hoặc `5174`).

### 3. Tài khoản kiểm thử mặc định (Keycloak)
*   **Email:** `sme-admin@example.com`
*   **Mật khẩu:** `admin123`
*   **Quyền hạn:** Workspace Admin (Tenant A).

---

## 🧹 Lệnh Dọn Dẹp / Reset Dữ Liệu (Reset Platform Data)
Khi muốn làm sạch toàn bộ dữ liệu kiểm thử (Portal DB, Redis, Trino tables, S3 bucket, Keycloak realms) để thử nghiệm từ đầu, hãy chạy dòng lệnh sau trên máy host:
```bash
docker exec dp-backend python -m app.core.reset_db && docker exec dp-backend python -m app.core.reset_tools
```
