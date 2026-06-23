from sqlalchemy import Column, Integer, String, JSON, DateTime, func
from app.core.database import Base

class ConnectionModel(Base):
    __tablename__ = "connections"

    id = Column(Integer, primary_key=True, index=True)
    db_type = Column(String(50), nullable=False)
    host = Column(String(255), nullable=False)
    port = Column(String(10), nullable=False)
    db_name = Column(String(255), nullable=False)
    username = Column(String(255), nullable=False)
    password = Column(String(255), nullable=False)
    tenant_id = Column(String(50), nullable=False, default="default", index=True)
    tables = Column(JSON, nullable=False)  # List of tables to sync
    schedule_interval = Column(String(50), default="manual")  # 'manual', 'hourly', 'daily'
    telegram_chat_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
