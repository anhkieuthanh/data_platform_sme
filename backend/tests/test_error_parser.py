from app.services.error_parser import friendly_error_parser

def test_connection_refused():
    err = "sqlalchemy.exc.OperationalError: (psycopg2.OperationalError) connection to server at 'postgres' (172.18.0.2), port 5432 failed: Connection refused"
    assert "Could not connect to the source database" in friendly_error_parser(err)

def test_password_auth_failed():
    err = "psycopg2.OperationalError: connection to server at 'postgres' (172.18.0.2), port 5432 failed: FATAL:  password authentication failed for user 'postgres'"
    assert "Incorrect username or password" in friendly_error_parser(err)

def test_db_not_found():
    err = "FATAL: database 'unknown_db' does not exist"
    assert "Database name not found" in friendly_error_parser(err)

def test_table_not_found():
    err = "psycopg2.errors.UndefinedTable: relation 'non_existent_table' does not exist"
    assert "The selected table or collection does not exist" in friendly_error_parser(err)

def test_permission_denied():
    err = "psycopg2.errors.InsufficientPrivilege: permission denied for table users"
    assert "does not have sufficient read" in friendly_error_parser(err)

def test_s3_error():
    err = "botocore.exceptions.EndpointConnectionError: Could not connect to the endpoint URL: http://seaweedfs:8333"
    assert "error storing Parquet files in SeaweedFS S3" in friendly_error_parser(err)

def test_mongodb_connection_refused_with_docker_tip():
    err = "MongoDB connection failed: host.docker.internal:27017: [Errno 111] Connection refused (Tip: Since the backend is running inside Docker, use 'host.docker.internal' instead of 'localhost' to connect to the database on your macOS/Windows host)"
    res = friendly_error_parser(err)
    assert "Could not connect to the source database" in res
    assert "Tip: Since the backend is running inside Docker" in res
