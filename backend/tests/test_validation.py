import pytest
from pydantic import ValidationError
from app.api.endpoints.connections import ConnectionTestPayload, ConnectionSavePayload

def test_connection_test_payload_valid():
    payload = {
        "db_type": "postgresql",
        "host": "localhost",
        "port": "5432",
        "db_name": "my_db",
        "username": "user_name",
        "password": "my-password123!"
    }
    obj = ConnectionTestPayload(**payload)
    assert obj.db_type == "postgresql"
    assert obj.host == "localhost"
    assert obj.port == "5432"
    assert obj.db_name == "my_db"
    assert obj.username == "user_name"
    assert obj.password == "my-password123!"

def test_connection_test_payload_invalid_db_type():
    payload = {
        "db_type": "oracle",
        "host": "localhost",
        "port": "5432",
        "db_name": "my_db",
        "username": "user",
        "password": "pwd"
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionTestPayload(**payload)
    assert "Unsupported database type" in str(excinfo.value)

def test_connection_test_payload_invalid_host():
    payload = {
        "db_type": "postgresql",
        "host": "localhost; drop table users;",
        "port": "5432",
        "db_name": "my_db",
        "username": "user",
        "password": "pwd"
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionTestPayload(**payload)
    assert "Host must contain only alphanumeric characters" in str(excinfo.value)

def test_connection_test_payload_invalid_port():
    payload = {
        "db_type": "postgresql",
        "host": "localhost",
        "port": "invalid-port",
        "db_name": "my_db",
        "username": "user",
        "password": "pwd"
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionTestPayload(**payload)
    assert "Port must be a positive integer" in str(excinfo.value)

def test_connection_test_payload_invalid_db_name():
    payload = {
        "db_type": "postgresql",
        "host": "localhost",
        "port": "5432",
        "db_name": "db_name; drop table orders;",
        "username": "user",
        "password": "pwd"
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionTestPayload(**payload)
    assert "Database name must contain only alphanumeric characters" in str(excinfo.value)

def test_connection_save_payload_valid():
    payload = {
        "db_type": "mysql",
        "host": "127.0.0.1",
        "port": "3306",
        "db_name": "shop-db",
        "username": "root",
        "password": "password",
        "tables": ["users", "orders_list"],
        "schedule_interval": "daily"
    }
    obj = ConnectionSavePayload(**payload)
    assert obj.tables == ["users", "orders_list"]
    assert obj.schedule_interval == "daily"

def test_connection_save_payload_invalid_table():
    payload = {
        "db_type": "mysql",
        "host": "127.0.0.1",
        "port": "3306",
        "db_name": "shop-db",
        "username": "root",
        "password": "password",
        "tables": ["users", "orders; drop table;"],
        "schedule_interval": "daily"
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionSavePayload(**payload)
    assert "contains invalid characters" in str(excinfo.value)


def test_google_sheets_payload_valid():
    payload = {
        "db_type": "google_sheets",
        "host": "https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit",
        "port": "",
        "db_name": "",
        "username": "",
        "password": "",
        "tables": ["Sheet 1", "GDP Data Table"],
        "schedule_interval": "manual"
    }
    obj = ConnectionSavePayload(**payload)
    assert obj.db_type == "google_sheets"
    assert "docs.google.com/spreadsheets" in obj.host
    assert obj.tables == ["Sheet 1", "GDP Data Table"]


def test_google_sheets_payload_invalid_url():
    payload = {
        "db_type": "google_sheets",
        "host": "https://malicious-site.com/spreadsheets",
        "port": "",
        "db_name": "",
        "username": "",
        "password": ""
    }
    with pytest.raises(ValidationError) as excinfo:
        ConnectionTestPayload(**payload)
    assert "Google Sheets URL must be a valid docs.google.com/spreadsheets link" in str(excinfo.value)


def test_mongodb_payload_valid():
    payload = {
        "db_type": "mongodb",
        "host": "localhost",
        "port": "27017",
        "db_name": "test_db",
        "username": "admin",
        "password": "secretpassword"
    }
    obj = ConnectionTestPayload(**payload)
    assert obj.db_type == "mongodb"
    assert obj.host == "localhost"
    assert obj.port == "27017"
    assert obj.db_name == "test_db"
    assert obj.username == "admin"
    assert obj.password == "secretpassword"


def test_mongodb_payload_empty_credentials():
    payload = {
        "db_type": "mongodb",
        "host": "127.0.0.1",
        "port": "27017",
        "db_name": "local",
        "username": "",
        "password": ""
    }
    obj = ConnectionTestPayload(**payload)
    assert obj.db_type == "mongodb"
    assert obj.host == "127.0.0.1"
    assert obj.port == "27017"
    assert obj.db_name == "local"
    assert obj.username == ""
    assert obj.password == ""


