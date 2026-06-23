# Kế hoạch chi tiết Phase 3: Go-To-Market & Analytics (Sprints 9-12)

Phase 3 tập trung vào việc đưa sản phẩm tiếp cận khách hàng thực tế (Private Beta), mở rộng khả năng kết nối SaaS, và hoàn thiện trải nghiệm tự phục vụ (Self-Service) kết hợp nhúng báo cáo Metabase tự động cho từng Tenant.

---

## Sprint 9: Trải nghiệm Private Beta & Tối ưu hóa Onboarding (2 Tuần)
* **Mục tiêu**: Đưa 5-10 khách hàng SME đầu tiên vào hệ thống một cách mượt mà nhất. Quan sát và phân tích hành vi của họ khi sử dụng công cụ Onboarding Tour vừa được xây dựng để tối ưu hóa trải nghiệm tự phục vụ.

* **Hoạt động & Công nghệ**:
  * **Frontend**: Gắn các công cụ Tracking UI (như PostHog hoặc Hotjar) để ghi lại tương tác và heatmap (nơi người dùng click hụt, thời gian hoàn thành Onboarding Tour).
  * **UX/UI Polish**: Dựa trên feedback thực tế từ nhóm Private Beta để tinh chỉnh câu chữ chỉ dẫn, vị trí tooltip, cũng như tối ưu hóa tốc độ tải trang.
  * **Feedback loop**: Thiết lập form feedback hoặc nút liên hệ nhanh hỗ trợ trực tiếp.

* **Đầu ra**: 5-10 khách hàng đầu tiên onboard và hoàn tất kết nối database mà không cần đội ngũ kỹ thuật can thiệp thủ công.

---

## Sprint 10: Mở rộng Nguồn Dữ Liệu SaaS & Tự động Hóa OAuth2 (2 Tuần)
* **Mục tiêu**: SMEs không chỉ sử dụng CSDL SQL truyền thống (PostgreSQL, MySQL) mà còn có nhu cầu kết nối dữ liệu từ các file làm việc và chiến dịch marketing. Tích hợp thêm các SaaS connectors phổ biến.

* **Hoạt động & Công nghệ**:
  * **Backend (`dlt_service.py`)**: Tích hợp các verified sources của `dlt` để hỗ trợ **Google Sheets** (bảng tính) và **Shopify** hoặc **Facebook Ads**.
  * **Frontend**:
    * Cập nhật `DataWizard.svelte` để bổ sung logo và các trường cấu hình tương ứng với các nguồn dữ liệu mới.
    * Xây dựng luồng nhập Credentials hoặc thiết lập cơ chế OAuth2 (cho Google/Facebook) / nhập mã Token bảo mật (cho Shopify/Sheets qua Service Account JSON).

* **Đầu ra**: Khách hàng có thể kết nối chiến dịch marketing hoặc file doanh thu dạng Google Sheets trực tiếp vào Lakehouse.

---

## Sprint 11: Tính Năng "Sync Now" & Tự Phục Vụ Giám Sát Nâng Cao (2 Tuần)
* *Lưu ý: Bộ chẩn đoán lỗi tiếng Việt và hiển thị logs chi tiết đã được triển khai hoàn tất ở Sprint 6.*
* **Mục tiêu**: Trao quyền kiểm soát thời gian đồng bộ dữ liệu cho người dùng và nâng cấp giao diện theo dõi sức khỏe hệ thống.

* **Hoạt động & Công nghệ**:
  * **Backend (`connections.py` & Dagster API)**: Xây dựng API `/api/connections/{connection_id}/sync` cho phép kích hoạt ngay lập tức Dagster Job đồng bộ dữ liệu ("Sync Now") bằng cách gọi Dagster GraphQL API.
  * **Frontend**:
    * Tích hợp nút "Sync Now" (Đồng bộ ngay) trên màn hình Ingestion Wizard và System Monitor.
    * Cập nhật `SystemMonitor.svelte` để hiển thị biểu đồ lịch sử đồng bộ (Gantt chart/Timeline) và lượng dữ liệu (số bản ghi/dung lượng) đã đồng bộ theo từng lần chạy.
    * Cho phép người dùng tự cấu hình Telegram Chat ID để nhận thông báo đồng bộ riêng của Tenant mình (thay vì dùng Telegram Token chung của hệ thống).

* **Đầu ra**: Khách hàng tự chủ động kích hoạt chạy sync ngay lập tức và theo dõi trực quan hiệu năng truyền dữ liệu của hệ thống.

---

## Sprint 12: Đóng gói Dashboard Mẫu Đa Tenant trên Metabase (Embedded Metabase Analytics) (2 Tuần)
* **Mục tiêu**: Người dùng non-tech sau khi kết nối dữ liệu cần được nhìn thấy báo cáo ngay lập tức mà không phải tự xây dựng câu lệnh SQL hay vẽ biểu đồ từ đầu.

* **Hoạt động & Công nghệ**:
  * **Metabase Integration**: Thiết kế sẵn các mẫu Dashboard (Template) trên Metabase trỏ tới các bảng đích tiêu chuẩn (ví dụ: orders, users) từ nguồn Postgres/MySQL/Google Sheets.
  * **Backend (Automation Layer)**:
    * Xây dựng API tự động đăng ký nguồn dữ liệu mới (Trino catalog tương ứng của tenant) vào Metabase thông qua Metabase REST API.
    * Tự động sao chép (clone) Dashboard mẫu và gán nguồn dữ liệu mới của tenant tương ứng.
    * Sử dụng cơ chế Metabase JWT Embedding để tạo URL nhúng có chữ ký số (Signed Embed URL) an toàn cho từng tenant.
  * **Frontend**:
    * Cập nhật `AnalyticsWorkspace.svelte` thay thế iframe tĩnh bằng Embed URL động sinh từ backend.

* **Đầu ra**: Đạt được "Ah-ha moment" tối đa. Khách hàng kết nối dữ liệu thành công, 1-2 phút sau mở tab Analytics đã thấy ngay biểu đồ doanh thu, sản phẩm bán chạy chuyên nghiệp.