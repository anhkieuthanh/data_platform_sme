import sys
import os

# Thêm thư mục backend vào python path để import được app
sys.path.append("/Users/atif/Public/Data_Platform/backend")

# Thiết lập env default nếu chưa có
os.environ.setdefault("GRAVITINO_URL", "http://localhost:8090")

from app.services.gravitino_service import init_gravitino, create_schema_if_not_exists

print("=== Starting Gravitino Init Test ===")
init_gravitino()
print("=== Testing Schema Creation ===")
create_schema_if_not_exists("mock_source_db")
print("=== Finished ===")
