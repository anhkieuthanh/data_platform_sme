from app.services.error_parser import friendly_error_parser

def test_connection_refused():
    err = "sqlalchemy.exc.OperationalError: (psycopg2.OperationalError) connection to server at 'postgres' (172.18.0.2), port 5432 failed: Connection refused"
    assert "Không thể kết nối tới cơ sở dữ liệu nguồn" in friendly_error_parser(err)

def test_password_auth_failed():
    err = "psycopg2.OperationalError: connection to server at 'postgres' (172.18.0.2), port 5432 failed: FATAL:  password authentication failed for user 'postgres'"
    assert "Sai tên đăng nhập hoặc mật khẩu" in friendly_error_parser(err)

def test_db_not_found():
    err = "FATAL: database 'unknown_db' does not exist"
    assert "Không tìm thấy cơ sở dữ liệu" in friendly_error_parser(err)

def test_table_not_found():
    err = "psycopg2.errors.UndefinedTable: relation 'non_existent_table' does not exist"
    assert "Bảng dữ liệu đã chọn không tồn tại" in friendly_error_parser(err)

def test_permission_denied():
    err = "psycopg2.errors.InsufficientPrivilege: permission denied for table users"
    assert "không có đủ quyền đọc" in friendly_error_parser(err)

def test_s3_error():
    err = "botocore.exceptions.EndpointConnectionError: Could not connect to the endpoint URL: http://seaweedfs:8333"
    assert "gặp sự cố khi lưu trữ dữ liệu Parquet lên SeaweedFS S3" in friendly_error_parser(err)
