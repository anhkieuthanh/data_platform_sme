# Danh sách các Sprint thuộc Phase 2: Production Ready & Resilience

Phase 2 tập trung nâng cấp nền tảng Lakehouse MVP thành phiên bản sẵn sàng phục vụ thực tế (Production-Ready) với tính ổn định cao, tối ưu hiệu năng và quy trình Onboarding hoàn thiện.

---

## Sprint 5: Dogfooding & Rà soát Bug (Bug Squashing) - 2 Tuần
**Mục tiêu**: Đưa dữ liệu thực tế nội bộ chạy thử nghiệm, phát hiện và sửa các lỗi phát sinh do sự đa dạng của cấu trúc dữ liệu nguồn và tối ưu hóa trải nghiệm người dùng (UX).

*   **DevOps & Backend**:
    *   Mở rộng xử lý đa kiểu dữ liệu (data type mappings) trong `dlt_service.py` cho PostgreSQL/MySQL (JSONB, custom Enum, Arrays, UUID...).
    *   Cấu hình cơ chế Schema Evolution tự động của `dlt` để tự động nâng cấp bảng Iceberg khi nguồn thay đổi.
    *   Xây dựng bộ lọc làm sạch dữ liệu đầu vào (Input Sanitization) tại `/api/connections` để tránh tấn công SQL Injection và lỗi định dạng.
*   **Frontend**:
    *   Hoàn thiện thông báo dạng Toast để cảnh báo trực quan khi xảy ra lỗi API.
    *   Tối ưu các trạng thái chờ (loading/spinner) cho các tác vụ tốn thời gian như kiểm tra kết nối database.
*   **Đầu ra (Deliverable)**: Phiên bản chạy ổn định với các nguồn cơ sở dữ liệu nội bộ thực tế, không bị crash luồng đồng bộ.

---

## Sprint 6: Sự bền bỉ & Xử lý Ngoại lệ (Resiliency & Error Handling) - 2 Tuần
**Mục tiêu**: Đảm bảo hệ thống tự phục hồi trước các lỗi mạng tạm thời, gửi thông báo cảnh báo tức thì cho đội DevOps và hiển thị lỗi thân thiện đến người dùng.

*   **Backend & Dagster**:
    *   Cấu hình `RetryPolicy` cho dlt sync jobs trong Dagster `repository.py` (Mặc định thử lại 3 lần, giãn cách exponential backoff).
    *   Đăng ký `failure_sensor` trong Dagster gửi cảnh báo tự động qua **Slack Webhook** khi một job đồng bộ thất bại liên tiếp 3 lần.
    *   Viết parser chuyển đổi log lỗi thô (Python tracebacks) thành thông báo thân thiện lưu vào bảng lịch sử chạy.
*   **Frontend**:
    *   Thiết kế khung hiển thị lỗi thông minh (Friendly Error Diagnostics) trên màn hình `System Monitor`.
    *   Thêm tuỳ chọn "Xem log thô" ẩn dưới chế độ Advanced dành cho IT Administrator.
*   **Đầu ra (Deliverable)**: Job tự động thử lại khi mất kết nối mạng. Tin nhắn cảnh báo gửi về Slack thành công khi lỗi xảy ra. Người dùng nhìn thấy giao diện giải thích lỗi rõ ràng.

---

## Sprint 7: Tối ưu Hóa Hạ tầng & Chịu tải (Performance Tuning) - 2 Tuần
**Mục tiêu**: Tối ưu hóa hiệu năng truy vấn Trino trên SeaweedFS S3, cấu hình giới hạn tài nguyên các container và thực hiện các tác vụ bảo trì nén bảng định kỳ.

*   **DevOps**:
    *   Cấu hình giới hạn tài nguyên `deploy.resources.limits` (CPU/Memory) cho `dp-trino` và `dp-dagster-daemon` trong `docker-compose.yml`.
    *   Thực hiện Stress-test trên SeaweedFS S3 Gateway với tải trọng giả lập 50 truy vấn đồng thời từ Trino.
*   **Backend**:
    *   Xây dựng script chạy định kỳ (Dagster Cron Job) gọi lệnh bảo trì bảng Apache Iceberg qua Trino:
        *   `ALTER TABLE ... EXECUTE optimize` (Compaction: Nén các file Parquet nhỏ).
        *   `ALTER TABLE ... EXECUTE expire_snapshots` (Vacuum: Xóa lịch sử snapshots cũ để giải phóng ổ đĩa).
*   **Đầu ra (Deliverable)**: Hệ thống chạy ổn định dưới tải trọng cao mà không gây treo host. Tài nguyên được giới hạn an toàn giữa các tenant.

---

## Sprint 8: Đánh bóng & Chuẩn bị đón Khách (Polish & Pre-Beta Prep) - 2 Tuần
**Mục tiêu**: Hoàn thiện tài liệu hướng dẫn nhanh trực tiếp trên giao diện (Interactive Onboarding) và kiểm tra bảo mật chéo toàn bộ dữ liệu trước khi kích hoạt bản Private Beta.

*   **Backend**:
    *   Thiết lập cấu hình CORS nghiêm ngặt cho môi trường Production, bổ sung Rate Limiter bảo vệ API.
    *   Viết kịch bản kiểm thử bảo mật tự động `test_security_isolation.py` kiểm định ranh giới cách ly đa thuê (Multi-tenant isolation) ở mức S3 Buckets, API Logs và Gravitino Catalog.
*   **Frontend**:
    *   Tích hợp bộ tooltip tương tác (Interactive Onboarding Tutorial) hướng dẫn người dùng từng bước khi đăng nhập lần đầu.
    *   Làm mịn các hiệu ứng chuyển trang, micro-animations và hoàn thiện trang thái "Không có dữ liệu" (Empty States).
*   **Đầu ra (Deliverable)**: Phiên bản Alpha đóng gói hoàn chỉnh, báo cáo bảo mật cách ly tenant đạt 100% thành công, sẵn sàng đón nhận 5-10 khách hàng dùng thử đầu tiên.
