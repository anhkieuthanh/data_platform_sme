from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.core.database import Base

class FeedbackModel(Base):
    __tablename__ = "feedbacks"

    id = Column(Integer, primary_key=True, index=True)
    tenant_id = Column(String(50), nullable=False, default="default", index=True)
    rating = Column(Integer, nullable=False)  # 1 to 5 stars
    comment = Column(Text, nullable=False)
    user_email = Column(String(255), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
