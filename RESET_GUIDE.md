# Hướng Dẫn Reset Toàn Bộ Dữ Liệu Hệ Thống (Platform Reset Guide)

Tài liệu này hướng dẫn chi tiết cách xóa sạch và reset toàn bộ dữ liệu thử nghiệm (test data) của hệ thống Data Platform, đưa tất cả các thành phần về trạng thái mặc định ban đầu.

---

## 📌 Các Thành Phần Được Reset
Quy trình reset sẽ làm sạch dữ liệu ở các công cụ sau:
1. **Portal Database (SQLite)**: Xóa sạch toàn bộ thông tin về Workspaces, Data Connections, Ingestion Runs, Alerts, và Feedback.
2. **Redis Cache**: Flush sạch toàn bộ bộ nhớ đệm.
3. **Trino / Iceberg**: Duyệt qua và xóa tất cả các schemas của Tenant (bắt đầu bằng `tenant_*`) và toàn bộ bảng bên trong chúng.
4. **SeaweedFS S3**: Xóa toàn bộ file dữ liệu Parquet lưu trữ trong bucket `lakehouse`.
5. **Gravitino Metadata Catalog**: Hủy đăng ký tất cả các schemas đã được đồng bộ để tránh xung đột siêu dữ liệu.
6. **Keycloak (SSO/IAM)**: Xóa hoàn toàn Realm `data-platform` để dọn dẹp các nhóm (groups) và tài khoản người dùng thử nghiệm, sau đó tái khởi tạo các cấu hình mặc định (`tenant_a`, `tenant_b`, người dùng `sme-admin@example.com`).
7. **Dagster**: Tải lại (reload) workspace để đồng bộ hóa các pipeline chạy đồng bộ dữ liệu.

---

## 🛠 Hướng Dẫn Thực Hiện

Để reset toàn bộ hệ thống, bạn chỉ cần thực hiện 2 lệnh sau trên terminal của máy host (ở thư mục gốc của dự án):

### Bước 1: Reset Cơ Sở Dữ Liệu Portal & Redis
Chạy script `reset_db` bên trong container `dp-backend` để xóa dữ liệu SQLite và dọn dẹp Redis cache:
```bash
docker exec dp-backend python -m app.core.reset_db
```

> [!NOTE]
> Lệnh này sẽ xóa các bảng dữ liệu của portal nhưng vẫn giữ nguyên cấu trúc schema rỗng và sẵn sàng cho việc onboarding mới.

### Bước 2: Reset Các Công Cụ Lakehouse & Keycloak
Chạy script `reset_tools` bên trong container `dp-backend` để thực hiện dọn dẹp sâu toàn bộ các hạ tầng lưu trữ và IAM:
```bash
docker exec dp-backend python -m app.core.reset_tools
```

---

## ⚡ Lệnh Tiện Ích Reset Nhanh (One-Liner)
Để dọn dẹp toàn bộ hệ thống chỉ bằng một dòng lệnh duy nhất, bạn có thể copy-paste lệnh sau vào terminal:

```bash
docker exec dp-backend python -m app.core.reset_db && docker exec dp-backend python -m app.core.reset_tools
```

---

## 🔍 Chi Tiết Kịch Bản Reset

### 1. Script `reset_db.py`
Nằm tại thư mục [reset_db.py](file:///Users/atif/Public/Data_Platform/backend/app/core/reset_db.py), script này thực hiện:
* Kết nối tới cơ sở dữ liệu SQLite cục bộ qua SQLAlchemy.
* Gọi lệnh xóa bản ghi trên các model: `ConnectionRunModel`, `DataAlertModel`, `DbtModelModel`, `FeedbackModel`, `ConnectionModel`, `TenantWorkspaceModel`.
* Kết nối và gọi lệnh `redis_client.flushall()` để làm sạch cache.

### 2. Script `reset_tools.py`
Nằm tại thư mục [reset_tools.py](file:///Users/atif/Public/Data_Platform/backend/app/core/reset_tools.py), script này thực hiện:
* **Trino**: Thực hiện kết nối thông qua thư viện `trino-python-client`, chạy lệnh `SHOW SCHEMAS` trong catalog `catalog_iceberg`. Với mỗi schema dạng `tenant_*`, chạy vòng lặp `DROP TABLE IF EXISTS` cho từng bảng trong đó, sau đó chạy `DROP SCHEMA IF EXISTS`.
* **SeaweedFS S3**: Sử dụng thư viện `boto3` quét toàn bộ các object hiện có trong bucket `lakehouse` và thực hiện xóa hàng loạt (bulk delete) theo từng cụm 1.000 file.
* **Gravitino**: Gọi REST API `DELETE /api/metalakes/{metalake}/catalogs/{catalog}/schemas/{schema}` để đồng bộ xóa siêu dữ liệu.
* **Keycloak**: Kết nối qua `KeycloakAdmin` REST API tới realm `master`, thực hiện xóa Realm `data-platform`, sau đó gọi phương thức tự động cấu hình lại `KeycloakService.initialize_keycloak()` để tạo lại Realm, Client (`portal-client`), group mappers, hai nhóm mặc định (`tenant_a`, `tenant_b`) và tài khoản `sme-admin@example.com` (mật khẩu mặc định: `admin123`).
* **Dagster**: Gọi hàm reload workspace nội bộ để các pipeline nhận diện lại cấu hình mới.

---

## ⚠️ Khắc Phục Sự Cố (Troubleshooting)

* **Lỗi kết nối Trino / Gravitino**: Đảm bảo các container đang hoạt động bình thường. Bạn có thể kiểm tra trạng thái container bằng lệnh:
  ```bash
  docker ps
  ```
* **Lưu ý về Keycloak**: Nếu bạn gặp lỗi không thể đăng nhập sau khi reset, hãy tải lại trang ứng dụng frontend (F5 hoặc Hard Reload) để làm mới session/token của ứng dụng, tránh dùng lại JWT token cũ đã bị vô hiệu hóa sau khi xóa realm.
* **Reset cơ sở dữ liệu Metabase**: Nếu Metabase không hiển thị màn hình cài đặt (Setup Wizard) hoặc bạn không đăng nhập được do cache dữ liệu cũ trong volume Postgres, hãy chạy lệnh sau:
  ```bash
  docker compose stop metabase && \
  docker exec dp-postgres psql -U postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'metabase_db' AND pid <> pg_backend_pid();" && \
  docker exec dp-postgres psql -U postgres -c "DROP DATABASE IF EXISTS metabase_db;" && \
  docker exec dp-postgres psql -U postgres -c "CREATE DATABASE metabase_db;" && \
  docker compose start metabase
  ```
