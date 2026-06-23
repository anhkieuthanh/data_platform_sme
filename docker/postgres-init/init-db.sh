#!/bin/bash
set -e

# Khởi tạo các Database cho từng service
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE DATABASE portal_db;
    CREATE DATABASE keycloak_db;
    CREATE DATABASE gravitino_db;
    CREATE DATABASE dagster_db;
    CREATE DATABASE mock_source_db;
    CREATE DATABASE metabase_db;
EOSQL

# Thiết lập bảng và dữ liệu mẫu cho database mock_source_db
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "mock_source_db" <<-EOSQL
    -- Tạo kiểu enum cho trạng thái đơn hàng
    CREATE TYPE order_status AS ENUM ('pending', 'completed', 'cancelled');

    -- Tạo bảng Users
    CREATE TABLE users (
        id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        email VARCHAR(100) UNIQUE NOT NULL,
        profile JSONB,
        tags VARCHAR(50)[],
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Tạo bảng Products
    CREATE TABLE products (
        id SERIAL PRIMARY KEY,
        sku UUID DEFAULT gen_random_uuid(),
        name VARCHAR(100) NOT NULL,
        price NUMERIC(10, 2) NOT NULL,
        category VARCHAR(50) NOT NULL,
        metadata JSONB
    );

    -- Tạo bảng Orders
    CREATE TABLE orders (
        id SERIAL PRIMARY KEY,
        user_id INT REFERENCES users(id) ON DELETE CASCADE,
        product_id INT REFERENCES products(id) ON DELETE CASCADE,
        quantity INT NOT NULL CHECK (quantity > 0),
        status order_status DEFAULT 'pending',
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Chèn dữ liệu mẫu Users
    INSERT INTO users (name, email, profile, tags) VALUES
    ('Nguyen Van A', 'a@example.com', '{"theme": "dark", "notifications": true}', ARRAY['admin', 'staff']),
    ('Tran Thi B', 'b@example.com', '{"theme": "light", "notifications": false}', ARRAY['customer']),
    ('Le Van C', 'c@example.com', '{"theme": "dark", "notifications": true}', ARRAY['customer', 'vip']),
    ('Pham Minh D', 'd@example.com', NULL, ARRAY['guest']),
    ('Hoang Lan E', 'e@example.com', '{"theme": "system", "notifications": true}', NULL);

    -- Chèn dữ liệu mẫu Products
    INSERT INTO products (name, price, category, metadata) VALUES
    ('Laptop Dell XPS', 1500.00, 'Electronics', '{"weight_kg": 1.2, "dimensions": {"w": 30, "h": 20, "d": 2}}'),
    ('Bàn phím cơ Keychron', 120.00, 'Accessories', '{"backlight": "RGB", "layout": "TKL"}'),
    ('Chuột Logitech MX Master 3', 100.00, 'Accessories', '{"dpi": 4000, "wireless": true}'),
    ('Màn hình LG Ultrawide 34 inch', 450.00, 'Electronics', '{"resolution": "3440x1440", "refresh_rate": "144Hz"}'),
    ('Sách Lập trình Python cơ bản', 15.50, 'Books', '{"pages": 350, "format": "paperback"}');

    -- Chèn dữ liệu mẫu Orders
    INSERT INTO orders (user_id, product_id, quantity, status) VALUES
    (1, 1, 1, 'completed'),
    (1, 3, 1, 'completed'),
    (2, 2, 2, 'pending'),
    (3, 4, 1, 'completed'),
    (4, 5, 3, 'cancelled'),
    (5, 1, 1, 'pending'),
    (2, 5, 1, 'completed'),
    (3, 3, 2, 'pending');
EOSQL
