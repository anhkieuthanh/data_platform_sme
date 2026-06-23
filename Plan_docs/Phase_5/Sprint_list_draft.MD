# Kế hoạch chi tiết Phase 5: Enterprise Scaling, AI Co-Pilot & Reverse ETL (Sprints 17-20)

Phase 5 tập trung vào việc đưa nền tảng dữ liệu SME lên tầm cao mới bằng cách tích hợp trí tuệ nhân tạo (AI Co-Pilot), kích hoạt dữ liệu ngược (Reverse ETL), nâng cao bảo mật & quản trị dữ liệu cấp doanh nghiệp (Governance & Column-Level Security), và tự động hóa giám sát chất lượng dữ liệu (Data Observability).

---

## Sprint 17: Trợ lý Dữ liệu AI & Tự động sinh SQL (AI Co-Pilot & Text-to-SQL)

*   **Mục tiêu**: Giúp người dùng nghiệp vụ (non-tech) có thể dễ dàng truy vấn, tạo biểu đồ và khám phá dữ liệu bằng ngôn ngữ tự nhiên thông qua giao diện trò chuyện tích hợp LLM.
*   **Hoạt động & Công nghệ**:
    *   **AI SQL Generator Service**:
        *   Xây dựng API endpoint `/api/ai/query` trên FastAPI backend.
        *   Tích hợp SDK của Google Gemini (Gemini 1.5 Flash/Pro) hoặc OpenAI GPT-4o.
        *   Sử dụng metadata động từ `GravitinoService` và `Trino` (tên bảng, cấu trúc cột, kiểu dữ liệu, các mô tả bảng có sẵn) để cung cấp context chính xác cho mô hình (Semantic Prompt Injection).
    *   **Giao diện Chat Glassmorphism**:
        *   Thiết kế tab "AI Assistant" trên Svelte frontend với hiệu ứng kính mờ (glassmorphism) hiện đại, hỗ trợ micro-animations khi đang sinh truy vấn.
        *   Cho phép người dùng nhập câu hỏi (ví dụ: "Doanh thu của tháng này là bao nhiêu?"), xem câu lệnh SQL sinh ra, chạy thử trên Trino và hiển thị kết quả dưới dạng bảng hoặc biểu đồ tự động gợi ý.
    *   **Làm giàu Metadata bằng AI (AI Metadata Enrichment)**:
        *   Hỗ trợ quản trị viên tự động quét và tạo mô tả tiếng Việt chi tiết cho các bảng và cột dữ liệu thô mới nạp, sau đó lưu trực tiếp vào catalog của Apache Gravitino.
*   **Đầu ra**: Người dùng không biết SQL vẫn có thể khai thác dữ liệu trực tiếp trong 10 giây. Tăng đáng kể sự tương tác (user retention) và giá trị sử dụng của nền tảng.

---

## Sprint 18: Kích hoạt Dữ liệu & Đồng bộ ngược (Reverse ETL & Operational Data Sync)

*   **Mục tiêu**: Chuyển hóa Lakehouse từ kho lưu trữ thụ động thành động cơ thúc đẩy hành động (Data Activation). Tự động đẩy dữ liệu đã được làm sạch và phân tích từ Iceberg/Trino ngược trở lại các công cụ vận hành hàng ngày của doanh nghiệp.
*   **Hoạt động & Công nghệ**:
    *   **Động cơ Reverse ETL (Dagster Sync Pipelines)**:
        *   Thiết kế các pipeline lập lịch chạy định kỳ trong Dagster để chạy các truy vấn SQL tổng hợp trên Trino (ví dụ: danh sách khách hàng VIP, khách hàng có nguy cơ rời bỏ).
    *   **Cổng kết nối đích (Destinations Integration)**:
        *   **Google Sheets Sync**: Tự động ghi đè hoặc bổ sung kết quả truy vấn vào một trang tính Google Sheet được chia sẻ.
        *   **HubSpot / CRM Sync**: Đồng bộ các thuộc tính người dùng (ví dụ: `total_spend`, `last_active_date`) từ Iceberg về CRM thông qua REST API của HubSpot/Salesforce.
        *   **Email Marketing / Ads Sync**: Đẩy tệp email khách hàng mục tiêu sang Mailchimp hoặc Facebook Custom Audiences.
    *   **Giao diện Cấu hình Mapping**:
        *   Xây dựng UI cho phép người dùng chọn bảng Iceberg nguồn, chọn hệ thống đích, thiết lập quy tắc đối chiếu cột (Schema Mapping) và tần suất đồng bộ.
*   **Đầu ra**: Doanh nghiệp tự động hóa được quy trình marketing và bán hàng dựa trên dữ liệu thời gian thực mà không cần viết code tích hợp thủ công.

---

## Sprint 19: Quản trị Dữ liệu, Sơ đồ Luồng & Bảo mật Cột (Governance, Lineage & Column-level Security)

*   **Mục tiêu**: Đáp ứng các tiêu chuẩn bảo mật dữ liệu cấp doanh nghiệp lớn (GDPR/HIPAA-friendly), đảm bảo quyền riêng tư và giúp IT Manager kiểm soát hoàn toàn vòng đời của dữ liệu.
*   **Hoạt động & Công nghệ**:
    *   **Bảo mật cấp Cột & Che giấu Dữ liệu (Column-level Masking & RBAC)**:
        *   Tích hợp cơ chế gán nhãn bảo mật (Tag-based Security) của Apache Gravitino kết hợp với chính sách truy cập của Trino.
        *   Cấu hình tự động che giấu các trường nhạy cảm (PII như `phone_number`, `card_number`, `email`) dưới dạng `XXXX-XXX-123` đối với các tài khoản thuộc nhóm `Analyst`, chỉ hiển thị đầy đủ cho nhóm `Admin`.
    *   **Sơ đồ luồng dữ liệu trực quan (Interactive Data Lineage)**:
        *   Phân tích cấu hình dlt pipelines và dbt models để sinh tự động graph luồng đi của dữ liệu.
        *   Render graph động trên frontend bằng Mermaid.js hoặc D3.js: hiển thị rõ từ Database nguồn -> dlt Ingest -> Bảng Iceberg thô -> dbt Transform -> Bảng Iceberg sạch -> Metabase Dashboard / Data Alerts.
    *   **Nhật ký Kiểm toán (Comprehensive Audit Logs)**:
        *   Ghi lại toàn bộ lịch sử truy vấn dữ liệu từ Trino, các thao tác xuất file, và thay đổi cấu hình kết nối. Hỗ trợ giao diện xem và lọc log dành cho Admin.
*   **Đầu ra**: Đủ điều kiện vượt qua các đợt kiểm duyệt bảo mật (security audit) của khách hàng doanh nghiệp lớn (Enterprise customers).

---

## Sprint 20: Giám sát Chất lượng & Tự động phòng vệ Schema Drift (Data Observability & Drift Protection)

*   **Mục tiêu**: Đảm bảo dữ liệu luôn chính xác, tin cậy và ngăn chặn việc hỏng báo cáo/dashboard khi cấu trúc dữ liệu ở nguồn thay đổi đột ngột.
*   **Hoạt động & Công nghệ**:
    *   **Kiểm thử Chất lượng Dữ liệu tự động (Data Quality Testing)**:
        *   Tích hợp Soda Core hoặc cấu hình dbt tests trực tiếp vào Dagster pipeline.
        *   Cho phép người dùng cấu hình các luật kiểm tra nhanh trên giao diện (ví dụ: Cột `email` không được null, Cột `price` phải lớn hơn 0, Số lượng dòng mới không được lệch quá 50% so với ngày hôm trước).
    *   **Cảnh báo & Tự động dừng khi Schema Drift (Drift Protection)**:
        *   Sử dụng cơ chế schema contract của `dlt`. Khi phát hiện thay đổi cấu trúc bảng nguồn (ví dụ: cột bị xóa hoặc kiểu dữ liệu bị thay đổi có nguy cơ phá hỏng dbt models phía sau):
            *   Tự động tạm dừng (pause) luồng đồng bộ.
            *   Gửi thông báo khẩn cấp qua Telegram cảnh báo chi tiết sự thay đổi.
            *   Hiển thị trạng thái "Schema Drift - Action Required" trên Dashboard Portal kèm hướng dẫn khắc phục.
    *   **Bảng điều khiển Sức khỏe Dữ liệu (Data Health Dashboard)**:
        *   Hiển thị độ tươi mới của dữ liệu (Data Freshness), lịch sử chạy test chất lượng, và thống kê dung lượng tăng trưởng của Lakehouse.
*   **Đầu ra**: Tăng độ tin cậy của hệ thống báo cáo lên tuyệt đối. Giảm thiểu 90% thời gian debug của kỹ sư dữ liệu khi có sự cố nguồn cấp.
