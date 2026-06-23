# Hướng Dẫn Cấu Hình Và Khởi Chạy Từ A Đến Z (Platform Setup Guide)

Tài liệu này hướng dẫn chi tiết các bước cài đặt, cấu hình, và khởi chạy dự án Data Platform từ đầu trên môi trường phát triển local.

---

## 🏗 Tổng Quan Kiến Trúc
Hệ thống Data Platform được thiết kế dưới dạng **Multi-tenant Lakehouse Architecture**, bao gồm các thành phần:
* **Frontend**: Svelte (Vite + TypeScript) chạy trên cổng `5173`.
* **Backend**: FastAPI (Python) chạy trên cổng `8000` (Docker container: `dp-backend`).
* **Identity Management**: Keycloak (OIDC/IAM) chạy trên cổng `8080` (Docker container: `dp-keycloak`).
* **Metadata Catalog**: Apache Gravitino chạy trên cổng `8090` (Docker container: `dp-gravitino`).
* **Query Engine**: Trino chạy trên cổng `8060` (Docker container: `dp-trino`).
* **Object Storage**: SeaweedFS S3 Gateway chạy trên cổng `8333` (Docker container: `dp-seaweedfs`).
* **Pipeline Orchestrator**: Dagster chạy trên cổng `3000` (Docker container: `dp-dagster-webserver`).
* **BI Dashboard**: Metabase chạy trên cổng `3001` (Docker container: `dp-metabase`).
* **Metadata DB & Cache**: PostgreSQL (cổng `5435`) và Redis (cổng `6379`).

---

## 📋 Yêu Cầu Hệ Thống (Prerequisites)
Trước khi cài đặt, hãy đảm bảo máy tính của bạn đã có:
1. **Docker** & **Docker Compose** (Khuyến nghị 8GB+ RAM cấp phát cho Docker).
2. **Node.js** (Phiên bản v18 trở lên) và **npm**.
3. **Git** để quản lý mã nguồn.

---

## 🛠 Quy Trình Cài Đặt Từ A Đến Z

### Bước 1: Thiết Lập File Môi Trường (`.env`)
1. Tạo một bản sao từ file ví dụ:
   ```bash
   cp .env.example .env
   ```
2. Mở file `.env` và kiểm tra hoặc chỉnh sửa các cấu hình chính. Giá trị mặc định được thiết kế để chạy trực tiếp trên môi trường phát triển local của bạn:
   * `DATABASE_URL`: Đường dẫn kết nối CSDL PostgreSQL lưu trữ metadata.
   * `KEYCLOAK_URL`: Địa chỉ Keycloak phục vụ SSO.
   * `GRAVITINO_URL`: Địa chỉ Gravitino REST API.
   * `METABASE_EMBED_SECRET`: Khóa bí mật dùng để nhúng dashboard từ Metabase (Mặc định: `secret_metabase_token_embedding_key_12345`).

---

### Bước 2: Khởi Chạy Hạ Tầng Docker
Tại thư mục gốc của dự án, chạy lệnh sau để kéo (pull) các image và khởi chạy toàn bộ container dưới chế độ nền (background):

```bash
docker compose up -d
```

> [!TIP]
> Việc khởi tạo cụm dịch vụ lần đầu tiên có thể mất vài phút để tải ảnh Docker và khởi động. Bạn có thể kiểm tra trạng thái hoạt động của các dịch vụ bằng lệnh:
> `docker ps` hoặc xem log bằng `docker compose logs -f`.

---

### Bước 3: Cấu Hình & Tự Động Khởi Tạo Keycloak
Khi container `dp-backend` khởi chạy, nó sẽ tự động chạy script `KeycloakService.initialize_keycloak()` để:
* Tạo Realm `data-platform`.
* Tạo Client `portal-client` với cấu hình Redirect URIs và Web Origins đầy đủ.
* Đăng ký `group-mapper` hỗ trợ đa khách hàng (multi-tenancy).
* Tạo hai tenant mặc định: `tenant_a` và `tenant_b`.
* Tạo tài khoản quản trị thử nghiệm mặc định:
  * **Email / Username**: `sme-admin@example.com`
  * **Password**: `admin123`
  * **Group**: Thuộc `tenant_a`.

---

### Bước 4: Thiết Lập Metabase Để Nhúng Dashboard
Để sử dụng tab Analytics Workspace nhúng báo cáo từ Metabase, cần thực hiện setup ban đầu:

> [!TIP]
> **Trường hợp Metabase không hiển thị màn hình cài đặt (Setup Wizard) hoặc bạn không đăng nhập được:**
> Hãy chạy lệnh dưới đây trên terminal để xóa và tạo mới hoàn toàn cơ sở dữ liệu của Metabase, đưa Metabase trở lại trạng thái thiết lập ban đầu:
> ```bash
> docker compose stop metabase && \
> docker exec dp-postgres psql -U postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'metabase_db' AND pid <> pg_backend_pid();" && \
> docker exec dp-postgres psql -U postgres -c "DROP DATABASE IF EXISTS metabase_db;" && \
> docker exec dp-postgres psql -U postgres -c "CREATE DATABASE metabase_db;" && \
> docker compose start metabase
> ```

1. Mở trình duyệt và truy cập: `http://localhost:3001`.
2. Hoàn thành các bước hướng dẫn thiết lập tài khoản Admin đầu tiên của Metabase. 

   > [!IMPORTANT]
   > **Tài khoản Admin của Metabase phải trùng khớp hoàn toàn với cấu hình trong tệp `.env` của bạn:**
   > * **Email**: Trùng khớp với `METABASE_USER` (mặc định trong `.env` của bạn là: `admin@example.com`).
   > * **Mật khẩu (Password)**: Trùng khớp với `METABASE_PASSWORD` (mặc định trong `.env` của bạn là: `adminpassword123`).
   > 
   > Nếu bạn muốn đăng ký bằng Email/Password khác khi thiết lập Metabase, hãy cập nhật lại hai biến `METABASE_USER` và `METABASE_PASSWORD` trong tệp `.env` cho khớp, sau đó khởi động lại Backend:
   > ```bash
   > docker compose restart backend
   > ```

3. Bỏ qua (Skip) bước cấu hình database ban đầu.
4. Truy cập **Settings** (biểu tượng bánh răng góc trên bên phải) -> **Admin settings** -> **Settings** -> **Embedding**.
5. Bật tính năng **Interactive Embedding** (hoặc **Enable embedding**).
6. **Lưu ý quan trọng về Secret Key**:
   * Bạn **KHÔNG CẦN** sao chép khóa bí mật từ giao diện Metabase sang `.env`.
   * Khóa này đã được cấu hình tự động thông qua biến môi trường `MB_EMBEDDING_SECRET_KEY` trong `docker-compose.yml` (mặc định là `secret_metabase_token_embedding_key_12345`) khớp hoàn toàn với cấu hình backend.
   * Bạn chỉ cần bật tính năng nhúng lên (Enable/Interactive Embedding) là hệ thống sẽ tự hoạt động. Nếu bạn muốn đổi sang khóa khác, hãy sửa `METABASE_EMBED_SECRET` trong `.env` và khởi động lại backend & metabase.
   * Để cập nhật nếu có sửa đổi `.env`:
     ```bash
     docker compose restart backend metabase
     ```

---

### Bước 5: Cài Đặt & Khởi Chạy Frontend
1. Di chuyển vào thư mục code giao diện:
   ```bash
   cd frontend
   ```
2. Cài đặt các gói thư viện phụ thuộc:
   ```bash
   npm install
   ```
3. Khởi chạy máy chủ phát triển (Vite Dev Server):
   ```bash
   npm run dev
   ```
4. Giao diện ứng dụng lúc này sẽ chạy trên địa chỉ: **`http://localhost:5173`**.

---

## 🧪 Chạy Kiểm Thử Tự Động (E2E Playwright Tests)
Hệ thống tích hợp sẵn bộ kiểm thử tự động End-to-End từ việc onboarding tạo mới workspace, liên kết database nguồn, đồng bộ dữ liệu (ingestion), cấu hình alerts và quản lý người dùng:

1. Di chuyển vào thư mục frontend:
   ```bash
   cd frontend
   ```
2. Tải và cài đặt trình duyệt của Playwright (nếu chạy lần đầu):
   ```bash
   npx playwright install
   ```
3. Khởi chạy toàn bộ kịch bản kiểm thử:
   ```bash
   npx playwright test
   ```

---

## 🧹 Làm Sạch Và Khởi Động Lại Hệ Thống (Reset Data)
Bất kỳ lúc nào bạn muốn xóa sạch dữ liệu thử nghiệm phát sinh trong quá trình trải nghiệm và đưa toàn bộ cơ sở dữ liệu, S3, Trino, Gravitino, Keycloak về lại trạng thái ban đầu, hãy chạy lệnh:

```bash
docker exec dp-backend python -m app.core.reset_db && docker exec dp-backend python -m app.core.reset_tools
```

*Vui lòng xem thêm chi tiết cơ chế reset tại file [RESET_GUIDE.md](file:///Users/atif/Public/Data_Platform/RESET_GUIDE.md).*
