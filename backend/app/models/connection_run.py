from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, func
from app.core.database import Base

class ConnectionRunModel(Base):
    __tablename__ = "connection_runs"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(Integer, ForeignKey("connections.id", ondelete="CASCADE"), nullable=False)
    run_id = Column(String(100), unique=True, index=True, nullable=False)
    status = Column(String(50), nullable=False)  # 'started', 'success', 'failed'
    error_message = Column(Text, nullable=True)
    friendly_error = Column(Text, nullable=True)
    records_count = Column(Integer, nullable=True)
    bytes_synced = Column(Integer, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    finished_at = Column(DateTime, nullable=True)
