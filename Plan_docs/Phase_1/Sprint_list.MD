Sprint 0: Khởi tạo Hạ tầng (Foundation & Setup) - 1 Tuần
Mục tiêu: Dựng thành công môi trường Local/Dev cho toàn bộ team. Đảm bảo các component giao tiếp được với nhau ở mức cơ bản.

DevOps:

Viết file docker-compose chứa cụm lõi: SeaweedFS (Bắt buộc phải bật và cấu hình cổng weed s3 Gateway), Trino, Dagster, và Keycloak.

Đảm bảo Trino kết nối được với S3 Gateway của SeaweedFS.

Backend (FastAPI): Khởi tạo project, cấu hình kết nối DB nội bộ (Postgres) để lưu metadata của Portal.

Frontend (React/Svelte): Khởi tạo project, dựng Layout khung (Sidebar, Header, Routing).

Đầu ra (Deliverable): Mọi thành viên Dev gõ lệnh docker compose up là toàn bộ Stack chạy lên không báo lỗi.

Sprint 1: Luồng Ingestion Thần tốc với dlt - 2 Tuần
Mục tiêu: Khách hàng SME nhập thông tin Database trên UI, dữ liệu được kéo thẳng về lưu dưới dạng Iceberg trên SeaweedFS.

Frontend: Xây dựng màn hình "Data Source Wizard". Chứa form nhập thông tin (Host, Port, DB Name, User, Pass) của PostgreSQL/MySQL.

Backend: * Viết API /api/connections/test: Sử dụng dlt để kết nối thử và quét cấu trúc (Schema Discovery), trả về danh sách các bảng cho UI.

Viết API /api/connections/save: Nhận danh sách bảng khách hàng chọn, dùng thư viện dlt cấu hình và chạy luồng đẩy dữ liệu (1 lần duy nhất) thẳng vào SeaweedFS.

Đầu ra (Deliverable): Demo nhập thông tin trên web, bấm "Sync". Mở trình quản lý của SeaweedFS ra thấy các file .parquet (định dạng Iceberg) xuất hiện.

Sprint 2: Lập lịch, Catalog & Giám sát - 2 Tuần
Mục tiêu: Đưa tiến trình đồng bộ vào tự động hóa (Orchestration) và khai báo siêu dữ liệu (Metadata) rõ ràng.

Backend: * Tích hợp Apache Gravitino API: Mỗi khi tạo nguồn dữ liệu mới, tự động đăng ký Schema/Table vào Catalog để Trino hiểu được.

Tích hợp Dagster GraphQL API: Chuyển luồng chạy dlt (ở Sprint 1) thành các Cron Job chạy ngầm định kỳ (Hourly/Daily) do Dagster quản lý.

Frontend: * Xây dựng màn hình "System Monitor".

Gọi API backend để lấy trạng thái từ Dagster hiển thị lên UI: Tên Job, Trạng thái (Đang chạy/Thành công/Lỗi), Lần chạy cuối.

Đầu ra (Deliverable): Job tự động chạy vào đúng giờ đã hẹn. Giao diện báo cáo trạng thái xanh/đỏ chính xác theo thời gian thực.

Sprint 3: Tiêu thụ Dữ liệu (The BI Connection) - 2 Tuần
Mục tiêu: Trực quan hóa dữ liệu đã kéo về để chứng minh giá trị cho khách hàng SME.

DevOps: Dựng container Metabase và cấu hình kết nối với Trino (lúc này Trino đọc data qua Gravitino Catalog và S3 Gateway của SeaweedFS).

Frontend & Backend: * Xây dựng màn hình "Analytics/Workspace" trên Portal.

Tạo cơ chế chuyển hướng (Redirect) hoặc nhúng (iFrame) Metabase.

Đầu ra (Deliverable): Luồng dữ liệu hoàn chỉnh: Dữ liệu nguồn -> dlt -> SeaweedFS -> Trino -> Vẽ thành biểu đồ doanh thu hiển thị trên Metabase.

Sprint 4: Multi-tenancy & Phân quyền bảo mật (IAM) - 2 Tuần
Mục tiêu: Hoàn thiện tính năng cô lập dữ liệu để sẵn sàng bán SaaS cho nhiều công ty khác nhau.

Backend: * Tích hợp sâu với Keycloak Admin API.

Viết logic tự động cấp phát: Khi tạo Tenant mới (SME A) -> Tạo Namespace riêng trên Gravitino/SeaweedFS -> Phân quyền Trino chỉ cho phép SME A truy vấn data của SME A.

Frontend: * Xây dựng màn hình "User Management" (Quản lý người dùng).

Cho phép Admin của SME tự thêm/xóa tài khoản nhân viên và gán Role.

Đầu ra (Deliverable): Demo 2 công ty khác nhau đăng nhập vào Portal. Công ty A chỉ nhìn thấy data và biểu đồ của Công ty A, tuyệt đối không truy cập chéo được sang Công ty B. (Hoàn thiện MVP, sẵn sàng đi gặp khách hàng đầu tiên).