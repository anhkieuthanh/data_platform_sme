import os
from sqlalchemy import create_engine, text

def seed_db():
    database_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@postgres:5432/portal_db")
    # Replace database name with mock_source_db
    if "portal_db" in database_url:
        mock_db_url = database_url.replace("portal_db", "mock_source_db")
    else:
        mock_db_url = "postgresql://postgres:postgres@postgres:5432/mock_source_db"
        
    print(f"[Seeding] Connecting to mock source database: {mock_db_url}")
    engine = create_engine(mock_db_url)
    
    with engine.connect() as conn:
        print("[Seeding] Truncating existing tables...")
        conn.execute(text("DROP TABLE IF EXISTS orders CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS users CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS products CASCADE;"))
        conn.execute(text("DROP TYPE IF EXISTS order_status;"))
        
        print("[Seeding] Re-creating database structure...")
        conn.execute(text("CREATE TYPE order_status AS ENUM ('pending', 'completed', 'cancelled');"))
        
        conn.execute(text("""
            CREATE TABLE users (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) UNIQUE NOT NULL,
                profile JSONB,
                tags VARCHAR(50)[],
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        
        conn.execute(text("""
            CREATE TABLE products (
                id SERIAL PRIMARY KEY,
                sku UUID DEFAULT gen_random_uuid(),
                name VARCHAR(100) NOT NULL,
                price NUMERIC(10, 2) NOT NULL,
                category VARCHAR(50) NOT NULL,
                metadata JSONB
            );
        """))
        
        conn.execute(text("""
            CREATE TABLE orders (
                id SERIAL PRIMARY KEY,
                user_id INT REFERENCES users(id) ON DELETE CASCADE,
                product_id INT REFERENCES products(id) ON DELETE CASCADE,
                quantity INT NOT NULL CHECK (quantity > 0),
                status order_status DEFAULT 'pending',
                order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """))
        
        print("[Seeding] Inserting users...")
        conn.execute(text("""
            INSERT INTO users (name, email, profile, tags) VALUES
            ('Nguyen Van A', 'a@example.com', '{"theme": "dark", "notifications": true}', ARRAY['admin', 'staff']),
            ('Tran Thi B', 'b@example.com', '{"theme": "light", "notifications": false}', ARRAY['customer']),
            ('Le Van C', 'c@example.com', '{"theme": "dark", "notifications": true}', ARRAY['customer', 'vip']),
            ('Pham Minh D', 'd@example.com', NULL, ARRAY['guest']),
            ('Hoang Lan E', 'e@example.com', '{"theme": "system", "notifications": true}', NULL);
        """))
        
        print("[Seeding] Inserting products...")
        conn.execute(text("""
            INSERT INTO products (name, price, category, metadata) VALUES
            ('Laptop Dell XPS', 1500.00, 'Electronics', '{"weight_kg": 1.2, "dimensions": {"w": 30, "h": 20, "d": 2}}'),
            ('Bàn phím cơ Keychron', 120.00, 'Accessories', '{"backlight": "RGB", "layout": "TKL"}'),
            ('Chuột Logitech MX Master 3', 100.00, 'Accessories', '{"dpi": 4000, "wireless": true}'),
            ('Màn hình LG Ultrawide 34 inch', 450.00, 'Electronics', '{"resolution": "3440x1440", "refresh_rate": "144Hz"}'),
            ('Sách Lập trình Python cơ bản', 15.50, 'Books', '{"pages": 350, "format": "paperback"}');
        """))
        
        print("[Seeding] Inserting orders...")
        conn.execute(text("""
            INSERT INTO orders (user_id, product_id, quantity, status) VALUES
            (1, 1, 1, 'completed'),
            (1, 3, 1, 'completed'),
            (2, 2, 2, 'pending'),
            (3, 4, 1, 'completed'),
            (4, 5, 3, 'cancelled'),
            (5, 1, 1, 'pending'),
            (2, 5, 1, 'completed'),
            (3, 3, 2, 'pending');
        """))
        
        conn.execute(text("COMMIT;"))
        print("[Seeding] Mock database seeding completed successfully.")

if __name__ == "__main__":
    seed_db()
