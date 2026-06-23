from sqlalchemy import Column, String, DateTime, func
from app.core.database import Base

class TenantWorkspaceModel(Base):
    __tablename__ = "tenant_workspaces"

    id = Column(String(50), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    owner_email = Column(String(255), nullable=False, index=True)
    plan = Column(String(50), nullable=False, default="free_trial")
    status = Column(String(50), nullable=False, default="active")
    stripe_customer_id = Column(String(100), nullable=True)
    stripe_subscription_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
