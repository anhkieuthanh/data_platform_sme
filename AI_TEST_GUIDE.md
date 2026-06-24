# Hướng Dẫn Trải Nghiệm & Kiểm Thử Tính Năng AI Co-Pilot (AI Test Guide)

Tài liệu này cung cấp hướng dẫn từng bước để bạn kiểm thử tính năng **AI Co-Pilot (Hỏi đáp dữ liệu bằng tiếng Việt)** trên nền tảng Data Platform.

---

## 🤖 Nguyên Lý Hoạt Động Của AI Co-Pilot
Tính năng AI Co-Pilot giúp người dùng không có kiến thức kỹ thuật (non-tech) có thể dễ dàng truy vấn dữ liệu từ Lakehouse thông qua ngôn ngữ tự nhiên:
1. **Dịch câu hỏi sang SQL**: Nhận câu hỏi tiếng Việt từ người dùng, quét schema hiện tại của Tenant từ Trino, và dùng mô hình Gemini AI để sinh ra câu lệnh SQL tương thích với Trino.
2. **Cơ chế Fallback thông minh (Offline Mode)**: Nếu bạn không cấu hình `GEMINI_API_KEY`, hệ thống sẽ tự động chuyển sang chế độ **Mock Fallback** dựa trên schema thực tế để tự sinh câu lệnh SQL và đề xuất biểu đồ phù hợp.
3. **Bảo mật và cô lập dữ liệu (Multi-tenancy Security)**: Trước khi thực thi SQL trên Trino, backend sẽ kiểm tra câu lệnh để đảm bảo:
   * Chỉ được phép truy vấn dữ liệu thuộc schema của Tenant hiện tại.
   * Chặn hoàn toàn các câu lệnh sửa đổi/xóa dữ liệu (`DROP`, `DELETE`, `UPDATE`, v.v.).

---

## 🛠 Các Bước Thực Hiện Kiểm Thử

### Bước 1: Cấu Hình API Key (Không bắt buộc)
Bạn có thể lựa chọn 1 trong 2 chế độ sau:

* **Chế độ Real AI (Khuyên dùng)**: 
  1. Mở file `.env` ở thư mục gốc của dự án.
  2. Tìm biến `GEMINI_API_KEY` và điền khóa API của bạn vào (hoặc sử dụng khóa Gemini API có sẵn trong file `.env` nếu nó còn hạn mức).
  3. Khởi động lại Backend để nhận cấu hình:
     ```bash
     docker compose restart backend
     ```
* **Chế độ Mock Fallback (Chạy offline)**: Nếu không cấu hình khóa `GEMINI_API_KEY` (hoặc để trống), hệ thống sẽ tự động dùng thuật toán nội bộ phân tích bảng để sinh SQL tương ứng.

---

### Bước 2: Đồng Bộ Dữ Liệu Nguồn (Nếu chưa thực hiện)
AI cần có cấu trúc dữ liệu để hoạt động. Nếu bạn đã reset toàn bộ hệ thống ở bước trước:
1. Truy cập **`http://localhost:5173`** (đảm bảo frontend đang chạy).
2. Tạo và kích hoạt một Workspace mới (ví dụ: `Cửa hàng Demo`).
3. Trong tab **Data Source Wizard**:
   * Chọn loại nguồn là **PostgreSQL**.
   * Điền thông tin kết nối tới CSDL mock có sẵn:
     * **Host**: `postgres`
     * **Port**: `5432`
     * **Database Name**: `mock_source_db`
     * **User**: `postgres`
     * **Password**: `postgres`
   * Bấm **Test Connection** để kiểm tra và lấy danh sách bảng (`users`, `products`, `orders`).
   * Chọn tất cả các bảng và bấm **Start Ingestion Sync**. Chờ cho đến khi quá trình đồng bộ hoàn tất (trạng thái hiển thị logs thành công).

---

### Bước 3: Trải Nghiệm AI Co-Pilot
1. Chuyển sang tab **AI Co-pilot** ở sidebar bên trái.
2. Nhập các câu hỏi tiếng Việt mẫu dưới đây vào ô chat và bấm gửi:

* **Câu hỏi 1 (Tính tổng doanh thu)**: 
  * *Nhập*: `Tính tổng doanh thu bán hàng của hệ thống`
  * *AI phản hồi*: Sinh câu lệnh SQL tính `SUM` doanh số, hiển thị giải thích bằng tiếng Việt và đề xuất biểu đồ dạng **Table** hoặc **Bar**.
* **Câu hỏi 2 (Theo dõi xu hướng theo ngày)**: 
  * *Nhập*: `Thống kê số lượng đơn hàng theo ngày`
  * *AI phản hồi*: Sinh câu lệnh SQL sử dụng hàm `date_trunc('day', ...)` của Trino và đề xuất biểu đồ dạng **Line**.
* **Câu hỏi 3 (Thống kê phân bổ)**: 
  * *Nhập*: `Liệt kê danh sách 10 khách hàng đầu tiên`
  * *AI phản hồi*: Sinh câu lệnh SQL sử dụng `SELECT ... LIMIT 10` hiển thị dạng bảng dữ liệu.

3. Sau khi AI sinh ra câu lệnh SQL, bấm **Run Query** (Thực thi) để chạy trực tiếp trên Trino. Dữ liệu kết quả sẽ được hiển thị ngay bên dưới dưới dạng Bảng dữ liệu hoặc Biểu đồ trực quan (đường, cột, tròn) tương ứng.

---

### Bước 4: Kiểm Thử Ranh Giới Bảo Mật (Security Check)
Để xác thực lớp bảo mật truy vấn Trino có hoạt động tốt không, bạn có thể kiểm tra trực tiếp:
1. Trên giao diện editor SQL của AI Co-pilot, thử sửa câu lệnh SQL để truy vấn một bảng không tồn tại hoặc schema của tenant khác (ví dụ: đổi `tenant_xyz` sang schema khác).
2. Thử viết một câu lệnh phá hoại như:
   ```sql
   DROP TABLE tenant_xxxxx_mock_source_db.orders
   ```
3. Bấm **Run Query**.
4. **Kết quả mong đợi**: Hệ thống sẽ chặn ngay lập tức và hiển thị cảnh báo lỗi bảo mật màu đỏ:
   * `Cảnh báo bảo mật: Chỉ cho phép thực hiện các câu lệnh đọc dữ liệu (SELECT). Không được dùng từ khóa 'DROP'.`
   * Hoặc: `Bị từ chối truy cập: Bạn không có quyền truy vấn dữ liệu của tenant khác.`
