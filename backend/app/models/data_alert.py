from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime
from datetime import datetime
from app.core.database import Base

class DataAlertModel(Base):
    __tablename__ = "data_alerts"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(String(50), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    sql_query = Column(Text, nullable=False)
    threshold_condition = Column(String(10), nullable=False)  # 'lt', 'gt', 'eq', 'ne', 'lte', 'gte'
    threshold_value = Column(Float, nullable=False)
    telegram_chat_id = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    last_triggered_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
