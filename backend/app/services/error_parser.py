def friendly_error_parser(raw_err: str) -> str:
    """Phân tích lỗi traceback thô thành thông báo thân thiện bằng tiếng Việt."""
    if not raw_err:
        return "Lỗi không xác định hoặc không có mô tả chi tiết."
        
    raw_err_lower = raw_err.lower()
    
    if "connection refused" in raw_err_lower or "is the server running" in raw_err_lower or "host is unreachable" in raw_err_lower or "cannot connect" in raw_err_lower:
        return "Không thể kết nối tới cơ sở dữ liệu nguồn. Vui lòng kiểm tra lại địa chỉ IP (Host), Cổng (Port) hoặc cấu hình tường lửa (Firewall) của cơ sở dữ liệu."
    
    if "password authentication failed" in raw_err_lower or "access denied for user" in raw_err_lower or "1045" in raw_err_lower:
        return "Sai tên đăng nhập hoặc mật khẩu của cơ sở dữ liệu nguồn. Vui lòng kiểm tra và cập nhật lại thông tin tài khoản."
        
    if ("does not exist" in raw_err_lower and "database" in raw_err_lower) or "unknown database" in raw_err_lower:
        return "Không tìm thấy cơ sở dữ liệu (Database Name) trên máy chủ nguồn. Vui lòng kiểm tra lại tên database."
        
    if ("relation" in raw_err_lower and "does not exist" in raw_err_lower) or ("table" in raw_err_lower and "doesn't exist" in raw_err_lower):
        return "Bảng dữ liệu đã chọn không tồn tại hoặc đã bị xóa ở cơ sở dữ liệu nguồn."
        
    if "permission denied" in raw_err_lower or "select command denied" in raw_err_lower:
        return "Tài khoản cơ sở dữ liệu nguồn không có đủ quyền đọc (SELECT) đối với các bảng đã chọn."
        
    if "s3" in raw_err_lower or "seaweedfs" in raw_err_lower or "endpointconnectionerror" in raw_err_lower or "boto3" in raw_err_lower or "s3fs" in raw_err_lower:
        return "Hệ thống gặp sự cố khi lưu trữ dữ liệu Parquet lên SeaweedFS S3. Vui lòng kiểm tra trạng thái hạ tầng lưu trữ."
        
    if "trino" in raw_err_lower or "gravitino" in raw_err_lower or "iceberg" in raw_err_lower:
        return "Lỗi đồng bộ cấu trúc bảng sang Iceberg hoặc đăng ký Metadata trên Apache Gravitino. Vui lòng kiểm tra dịch vụ Trino/Gravitino."
        
    return f"Có lỗi xảy ra trong quá trình nạp và đồng bộ dữ liệu. Chi tiết lỗi: {raw_err}"
