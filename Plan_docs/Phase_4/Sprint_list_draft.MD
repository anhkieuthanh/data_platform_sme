# Kế hoạch chi tiết Phase 4: General Availability (GA) & Thương mại hóa (Sprints 13-16)

Phase 4 tập trung vào việc thương mại hóa nền tảng (SaaS Billing), tích hợp bảo mật định danh SSO thực tế với Keycloak, nâng cao khả năng chịu tải (HA/Scaling) và mở rộng các tính năng phân tích nâng cao (dbt & Data Alerts).

*Lưu ý quan trọng về tính đồng bộ với Codebase hiện tại:*
*   **Onboarding Product Tour**: Đã được hoàn thành sớm ở **Sprint 8** (sử dụng component [OnboardingTour.svelte](file:///Users/atif/Public/Data_Platform/frontend/src/components/OnboardingTour.svelte) thuần Svelte phong cách glassmorphic).
*   **Metabase Automation Layer**: Đã được triển khai hoàn tất ở **Sprint 12** (tự động đăng ký Trino catalog schema, deep-clone dashboard mẫu và sinh signed JWT URL). Đây là tiền đề cực kỳ vững chắc để thực hiện việc tự động cấp phát tài nguyên (Provisioning) ở Sprint 13 ngay khi có sự kiện thanh toán thành công.

---

## Sprint 13: Tự động hóa Đăng ký, SSO & Thanh toán (Self-Serve, Keycloak SSO & Stripe Billing)

*   **Mục tiêu**: Đưa nền tảng lên mô hình SaaS thực thụ. Khách hàng tự đăng ký, quẹt thẻ thanh toán và hệ thống tự động thiết lập toàn bộ tài nguyên (Workspace, Keycloak Group, Metabase Workspace) mà không cần can thiệp thủ công.
*   **Hoạt động & Công nghệ**:
    *   **Authentication (Keycloak SSO Integration)**:
        *   Thay thế bộ chuyển đổi Tenant giả lập (`X-Tenant-ID` header) bằng luồng đăng nhập SSO thực tế sử dụng `keycloak-js` ở frontend và xác thực JWT token mã hóa RS256 ở backend qua Keycloak.
        *   Tích hợp luồng Đăng ký (Self-Registration) trực tiếp trên Keycloak, tự động gán user mới vào Group/Realm của Tenant tương ứng.
    *   **Thanh toán (Stripe / VNPay Integration)**:
        *   Xây dựng API endpoint `/api/billing/webhook` xử lý các sự kiện từ cổng thanh toán (ví dụ: `checkout.session.completed`, `customer.subscription.deleted`).
        *   Thiết kế trang Pricing & Subscription trên frontend (Gói Free Trial 14 ngày, gói Pro cố định hoặc Pay-as-you-go dựa trên dung lượng lưu trữ thực tế của SeaweedFS).
    *   **Tự động hóa Cấp phát (Auto-Provisioning Engine)**:
        *   Khi Stripe Webhook báo thanh toán thành công: backend kích hoạt worker tự động tạo tenant ID mới, tạo keycloak group, và gọi `MetabaseService.setup_template_database_and_dashboard()` để chuẩn bị sẵn dashboard cho tenant đó.
*   **Đầu ra**: Doanh thu định kỳ (MRR) bắt đầu được ghi nhận tự động. Người dùng có thể tự đăng ký tài khoản và nâng cấp gói cước trực tiếp.

---

## Sprint 14: Trung tâm Hướng dẫn & Hỗ trợ Trực tuyến (Help Center & Crisp Live Chat)

*   **Mục tiêu**: Giúp người dùng non-tech kết nối dữ liệu thành công và tự giải quyết các sự cố thường gặp nhờ tài liệu hướng dẫn tích hợp và kênh hỗ trợ trực tiếp.
*   **Hoạt động & Công nghệ**:
    *   **Embedded Help Center**:
        *   Xây dựng tab "Help Center" trực quan trên frontend hiển thị tài liệu dạng Markdown (Step-by-step guides để cấu hình kết nối PostgreSQL, MySQL và Google Sheets).
        *   Tích hợp bộ chẩn đoán lỗi tiếng Việt (đã phát triển ở Sprint 6 qua `error_parser.py`) trực tiếp vào tài liệu hướng dẫn để khi đồng bộ lỗi, hệ thống gợi ý ngay link tài liệu tương ứng (ví dụ: "Lỗi kết nối IP" -> gợi ý bài viết "Cấu hình Whitelist IP").
    *   **Live Chat Integration**:
        *   Nhúng widget hỗ trợ trực tuyến (như Crisp hoặc Intercom) vào góc màn hình Portal.
        *   Liên kết thông tin định danh của người dùng (tên, email, tenant) từ Keycloak vào Live Chat session để hỗ trợ kỹ thuật nhanh chóng mà không cần hỏi lại thông tin.
*   **Đầu ra**: Trải nghiệm hỗ trợ chuyên nghiệp. Churn rate (tỷ lệ rời bỏ) giảm mạnh nhờ tài liệu chi tiết và kênh hỗ trợ tức thì.

---

## Sprint 15: Tối ưu Quy mô, Caching & Sẵn sàng chịu tải (Scalability, HA & Redis Caching)

*   **Mục tiêu**: Đảm bảo hệ thống vận hành trơn tru dưới tải cao (hàng trăm tenant cùng chạy ingestion định kỳ) và loại bỏ các điểm nghẽn (single point of failure).
*   **Hoạt động & Công nghệ**:
    *   **Redis Caching**:
        *   Tích hợp Redis vào Control Plane backend để cache các API trả dữ liệu tĩnh/ít thay đổi (như danh sách các runs lịch sử đồng bộ, siêu dữ liệu kết nối, hoặc cấu hình tenant).
        *   Giảm tải trực tiếp cho `portal_db` (Postgres) dưới tác động của cơ chế polling trạng thái từ frontend.
    *   **DevOps & High Availability (HA)**:
        *   Chuyển đổi các cấu hình container sang Kubernetes manifests:
            *   Cấu hình **Horizontal Pod Autoscaling (HPA)** tự động tăng/giảm số lượng Trino workers và Dagster task runners dựa trên tải CPU/RAM thực tế.
            *   Thiết lập HA cho Postgres (sử dụng Stolon hoặc Patroni) và SeaweedFS Filer (multi-master replication).
*   **Đầu ra**: Hệ thống chịu được tải cực đại, các truy vấn API nhanh gấp 5-10 lần nhờ Redis, sẵn sàng đưa sản phẩm lên môi trường Production thực tế.

---

## Sprint 16: Tích hợp Biến đổi dữ liệu dbt & Hệ thống Cảnh báo Dữ liệu (dbt Core & Contextual Data Alerts)

*   **Mục tiêu**: Chuyển đổi nền tảng từ EL (Extract-Load) thuần túy thành hệ thống ELT (Extract-Load-Transform) toàn diện cho SME và bổ sung tính năng cảnh báo thông minh.
*   **Hoạt động & Công nghệ**:
    *   **dbt Core Integration**:
        *   Tích hợp dbt-trino adapter vào Dagster pipeline.
        *   Cho phép người dùng định nghĩa các mô hình SQL (dbt models) để làm sạch, tổng hợp dữ liệu trực tiếp trên Iceberg/Trino.
        *   Dagster quản lý chuỗi chạy: `dlt ingestion` thành công -> kích hoạt `dbt run` -> làm mới các bảng báo cáo trên Metabase.
    *   **Cảnh báo dữ liệu (Contextual Data Alerts)**:
        *   Cho phép người dùng thiết lập các quy tắc cảnh báo bằng SQL threshold (ví dụ: "Gửi thông báo nếu tổng doanh thu ngày hôm nay < $500" hoặc "Có hơn 10 đơn hàng bị huỷ").
        *   Lập lịch chạy ngầm quét định kỳ qua Trino, khi thoả mãn điều kiện sẽ tự động gửi thông báo HTML đẹp mắt qua Telegram Chat ID riêng của tenant (sử dụng service `telegram_service.py` đã hoàn thiện ở Sprint 11).
*   **Đầu ra**: Tạo ra rào cản cạnh tranh lớn. SME có thể tự động hóa toàn bộ chu trình dữ liệu từ nguồn thô -> biến đổi dữ liệu sạch -> hiển thị biểu đồ và nhận cảnh báo kinh doanh tức thì.