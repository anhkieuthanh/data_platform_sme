Sprint 5: Dogfooding & Rà soát Bug (Bug Squashing) - 2 Tuần
Mục tiêu: Đưa dữ liệu thực tế của chính công ty bạn vào hệ thống. Tìm và diệt những lỗi chí mạng nhất.

Hoạt động: Đội ngũ nội bộ (Marketing, HR, hoặc Sales của bạn) sẽ đóng vai khách hàng SME, sử dụng nền tảng để kéo dữ liệu thật của công ty về.

Dev Task: Tập trung 100% vào việc fix các bug chặn luồng (blocker) mà team nội bộ phát hiện ra trong quá trình sử dụng. Tinh chỉnh lại UI/UX ở những chỗ gây bối rối.

Đầu ra: Một danh sách các bug đã được vá, nền tảng bắt đầu chạy ổn định với dữ liệu thực tế nội bộ.

Sprint 6: Sự bền bỉ & Xử lý Ngoại lệ (Resiliency & Error Handling) - 2 Tuần
Mục tiêu: Đảm bảo nền tảng không "chết đứng" khi có sự cố bên ngoài (rớt mạng, sai định dạng dữ liệu).

Backend & Dagster:

Thiết lập cơ chế Auto-Retry (Tự động thử lại) cho dlt trên Dagster khi kết nối đến database nguồn bị gián đoạn.

Xây dựng hệ thống cảnh báo (Alert). Khi một luồng kéo dữ liệu thất bại sau 3 lần thử, hệ thống tự động bắn tin nhắn vào kênh Slack của đội DevOps/Support nội bộ.

Frontend: Hiển thị chi tiết lỗi (Error Log) trên giao diện theo ngôn ngữ người dùng hiểu được (thay vì văng ra một đống code Python).

Sprint 7: Tối ưu Hóa Hạ tầng & Chịu tải (Performance Tuning) - 2 Tuần
Mục tiêu: Tinh chỉnh các bộ máy cốt lõi để đảm bảo tốc độ cao và chi phí hạ tầng thấp nhất.

DevOps:

Thực hiện Stress-test trên SeaweedFS S3 Gateway: Giả lập 50 truy vấn đồng thời từ Trino để xem bộ nhớ (RAM) và CPU phản ứng thế nào.

Cấu hình giới hạn tài nguyên (Resource Limits) trên Docker/Kubernetes để tránh việc một luồng kéo dữ liệu quá nặng làm treo toàn bộ hệ thống của các khách hàng khác.

Đầu ra: Hệ thống được tối ưu hóa, có báo cáo benchmark hiệu năng rõ ràng.

Sprint 8: Đánh bóng & Chuẩn bị đón Khách (Polish & Pre-Beta Prep) - 2 Tuần
Mục tiêu: Hoàn thiện các tính năng phụ trợ để sẵn sàng mời 5-10 khách hàng bên ngoài vào dùng thử.

Frontend/Backend:

Hoàn thiện luồng Onboarding: Gửi email chào mừng khi tạo tài khoản, thêm các tooltip hướng dẫn (hướng dẫn nhập thông tin host/port).

Kiểm tra chéo lại toàn bộ ranh giới bảo mật Multi-tenancy của Keycloak và Gravitino một lần cuối.

Đầu ra: Phiên bản Alpha hoàn chỉnh, đóng gói thành công. Đội ngũ Sales sẵn sàng mời khách hàng bên ngoài vào trải nghiệm Private Beta.