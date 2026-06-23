export interface GuideArticle {
  id: string;
  title: string;
  category: string;
  summary: string;
  content: string;
  errorKeywords: string[];
}

export const guides: GuideArticle[] = [
  {
    id: "network_firewall",
    title: "Cấu hình Whitelist IP & Tường lửa (Firewall)",
    category: "Kết nối mạng",
    summary: "Cách khắc phục lỗi 'Connection Refused' hoặc 'Host is Unreachable' bằng cách mở tường lửa cho địa chỉ IP của hệ thống.",
    errorKeywords: ["connection refused", "is the server running", "host is unreachable", "cannot connect"],
    content: `
      <h3>Lý do xảy ra lỗi</h3>
      <p>Máy chủ cơ sở dữ liệu nguồn của bạn đang chặn các kết nối đến từ bên ngoài (bao gồm cả server DataFlow) vì lý do an toàn bảo mật.</p>
      
      <h3>Cách khắc phục</h3>
      <ol>
        <li><strong>Lấy IP của DataFlow:</strong> Địa chỉ IP kết nối của DataFlow là <code>127.0.0.1</code> (hoặc địa chỉ IP public của máy chủ chạy DataFlow).</li>
        <li><strong>Cấu hình PostgreSQL (pg_hba.conf):</strong>
          <pre># Thêm dòng sau vào file pg_hba.conf của bạn:\nhost    all             all             [IP_DATAFLOW]/32          md5</pre>
        </li>
        <li><strong>Cấu hình Tường lửa AWS RDS / Cloud:</strong>
          <p>Truy cập Security Groups, thêm rule <strong>Inbound</strong> cho phép cổng CSDL của bạn (PostgreSQL: 5432, MySQL: 3306) nhận kết nối từ IP của DataFlow.</p>
        </li>
      </ol>
      <p class="mt-4 text-slate-400"><em>Sau khi cấu hình xong, hãy thử bấm "Test Connection" lại trên DataFlow.</em></p>
    `
  },
  {
    id: "credentials_guide",
    title: "Khởi tạo và Cập nhật Thông tin Đăng nhập",
    category: "Xác thực",
    summary: "Hướng dẫn sửa lỗi sai tên đăng nhập, sai mật khẩu, hoặc tài khoản đăng nhập CSDL bị vô hiệu hóa.",
    errorKeywords: ["password authentication failed", "access denied for user", "1045"],
    content: `
      <h3>Lý do xảy ra lỗi</h3>
      <p>Mật khẩu hoặc Username bạn nhập không trùng khớp với thông tin trong máy chủ cơ sở dữ liệu nguồn.</p>
      
      <h3>Cách khắc phục</h3>
      <ol>
        <li>Kiểm tra lại xem mật khẩu có chứa các ký tự đặc biệt bị mã hóa sai hay không.</li>
        <li><strong>Khởi tạo lại mật khẩu CSDL (MySQL):</strong>
          <pre>ALTER USER 'your_user'@'%' IDENTIFIED BY 'new_secure_password';\nFLUSH PRIVILEGES;</pre>
        </li>
        <li><strong>Khởi tạo lại mật khẩu CSDL (PostgreSQL):</strong>
          <pre>ALTER USER your_user WITH PASSWORD 'new_secure_password';</pre>
        </li>
      </ol>
      <p class="mt-4">Hãy chắc chắn rằng tài khoản này vẫn hoạt động bình thường bằng cách thử kết nối bằng các công cụ Client như DBeaver hoặc pgAdmin trước khi điền vào DataFlow.</p>
    `
  },
  {
    id: "user_permissions",
    title: "Cấp quyền SELECT truy cập dữ liệu bảng",
    category: "Phân quyền",
    summary: "Cách sửa lỗi 'Permission Denied' khi tài khoản CSDL của bạn không đủ quyền đọc dữ liệu từ các bảng mong muốn.",
    errorKeywords: ["permission denied", "select command denied"],
    content: `
      <h3>Lý do xảy ra lỗi</h3>
      <p>Tài khoản bạn dùng để cấu hình kết nối chỉ có quyền login chứ chưa được admin cấp quyền đọc (SELECT) dữ liệu.</p>
      
      <h3>Cách khắc phục</h3>
      <ol>
        <li><strong>Cấp quyền đối với PostgreSQL:</strong>
          <p>Chạy các lệnh SQL sau bằng tài khoản Superuser (postgres):</p>
          <pre>-- Cấp quyền kết nối tới database\nGRANT CONNECT ON DATABASE db_name TO user_name;\n\n-- Cấp quyền sử dụng schema\nGRANT USAGE ON SCHEMA public TO user_name;\n\n-- Cấp quyền đọc tất cả các bảng hiện có\nGRANT SELECT ON ALL TABLES IN SCHEMA public TO user_name;</pre>
        </li>
        <li><strong>Cấp quyền đối với MySQL:</strong>
          <pre>GRANT SELECT ON db_name.* TO 'user_name'@'%';\nFLUSH PRIVILEGES;</pre>
        </li>
      </ol>
    `
  },
  {
    id: "database_not_found",
    title: "Tên Cơ sở dữ liệu (Database Name) không tồn tại",
    category: "Cấu hình",
    summary: "Xử lý lỗi 'Unknown Database' hoặc 'Database does not exist' khi gõ sai tên database trong wizard.",
    errorKeywords: ["unknown database", "does not exist"],
    content: `
      <h3>Lý do xảy ra lỗi</h3>
      <p>Hệ thống kết nối được tới server của bạn nhưng không tìm thấy database nào có tên khớp với tên bạn đã cung cấp.</p>
      
      <h3>Cách khắc phục</h3>
      <ol>
        <li>Kiểm tra lại xem bạn có viết sai chính tả hoặc thừa khoảng trắng trong tên database hay không (tên DB có phân biệt chữ hoa/chữ thường ở một số HĐH).</li>
        <li>Liệt kê danh sách database đang có trên server bằng câu lệnh:
          <pre>-- PostgreSQL / MySQL\nSHOW DATABASES; -- Hoặc \\l trong PostgreSQL client</pre>
        </li>
      </ol>
    `
  },
  {
    id: "google_sheets_public",
    title: "Chia sẻ Google Sheets công khai",
    category: "SaaS Connectors",
    summary: "Cách cấu hình quyền chia sẻ liên kết trên Google Sheets để DataFlow đọc được dữ liệu bảng tính.",
    errorKeywords: ["docs.google.com/spreadsheets", "google_sheets"],
    content: `
      <h3>Yêu cầu kết nối</h3>
      <p>DataFlow hiện tại hỗ trợ đồng bộ dữ liệu từ Google Sheets công khai (Public Link) hoặc được chia sẻ ở chế độ "Người xem" (Viewer).</p>
      
      <h3>Các bước thực hiện</h3>
      <ol>
        <li>Mở file Google Sheets bạn cần đồng bộ.</li>
        <li>Bấm vào nút <strong>Chia sẻ (Share)</strong> ở góc trên bên phải.</li>
        <li>Tại mục <em>Quyền truy cập chung (General access)</em>, chuyển từ <strong>Hạn chế (Restricted)</strong> sang <strong>Bất kỳ ai có liên kết này (Anyone with the link)</strong>.</li>
        <li>Thiết lập vai trò bên cạnh là <strong>Người xem (Viewer)</strong>.</li>
        <li>Bấm <strong>Sao chép đường liên kết (Copy link)</strong> và dán vào DataFlow.</li>
      </ol>
      <p class="mt-4 text-amber-400">⚠️ Lưu ý: Tên các tab sheet bên trong bảng tính không nên chứa các ký tự đặc biệt để đảm bảo dlt sinh schema chính xác.</p>
    `
  },
  {
    id: "s3_seaweedfs_error",
    title: "Lỗi lưu trữ dữ liệu hệ thống (SeaweedFS S3)",
    category: "Hạ tầng",
    summary: "Lỗi kết nối tới cụm lưu trữ S3, không thể tải các file dữ liệu trung gian Parquet.",
    errorKeywords: ["s3", "seaweedfs", "endpointconnectionerror", "boto3", "s3fs"],
    content: `
      <h3>Lý do xảy ra lỗi</h3>
      <p>Backend DataFlow gặp sự cố kết nối tới gateway SeaweedFS S3 tại cổng 8333 hoặc phân vùng lưu trữ bị đầy dung lượng.</p>
      
      <h3>Cách khắc phục</h3>
      <ol>
        <li>Kiểm tra xem container <code>dp-seaweedfs</code> có đang hoạt động tốt hay không bằng lệnh:
          <pre>docker compose ps seaweedfs</pre>
        </li>
        <li>Truy cập giao diện quản trị SeaweedFS Filer tại <code>http://localhost:8888</code> để xem dung lượng phân vùng đĩa cứng.</li>
        <li>Nếu lỗi vẫn tiếp tục xảy ra, vui lòng liên hệ Quản trị viên hệ thống để kiểm tra logs dịch vụ.</li>
      </ol>
    `
  }
];

export function findArticleByError(rawError: string): GuideArticle | undefined {
  if (!rawError) return undefined;
  const errLower = rawError.toLowerCase();
  
  for (const article of guides) {
    for (const keyword of article.errorKeywords) {
      if (errLower.includes(keyword)) {
        return article;
      }
    }
  }
  return undefined;
}
