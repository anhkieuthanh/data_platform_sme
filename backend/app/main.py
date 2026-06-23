from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints.connections import router as connections_router
from app.api.endpoints.analytics import router as analytics_router
from app.api.endpoints.billing import router as billing_router
from app.api.endpoints.dbt import router as dbt_router
from app.api.endpoints.alerts import router as alerts_router
from app.api.endpoints.ai import router as ai_router
from app.services.gravitino_service import init_gravitino
from app.core.limiter import limiter
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

app = FastAPI(
    title="Data Platform Control Plane API",
    description="API Server for managing data connections, pipelines, and authorization.",
    version="1.0.0"
)

# Register slowapi rate limiter state and exception handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.on_event("startup")
def startup_event():
    from app.core.database import Base, engine
    import app.models
    Base.metadata.create_all(bind=engine)
    
    # Auto-migration for new Sprint 11 columns
    from sqlalchemy import text
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE connections ADD COLUMN IF NOT EXISTS telegram_chat_id VARCHAR(100)"))
            conn.execute(text("ALTER TABLE connection_runs ADD COLUMN IF NOT EXISTS records_count INTEGER"))
            conn.execute(text("ALTER TABLE connection_runs ADD COLUMN IF NOT EXISTS bytes_synced INTEGER"))
            conn.commit()
            print("[Database] Auto-migration successfully executed for Sprint 11 columns.")
        except Exception as e:
            print(f"[Database] Auto-migration error: {str(e)}")
            
    # Initialize Keycloak configurations
    from app.services.keycloak_service import KeycloakService
    KeycloakService.initialize_keycloak()
    
    init_gravitino()
    
    # Initialize Metabase templates on startup (errors are handled inside)
    from app.services.metabase_service import MetabaseService
    MetabaseService.setup_template_database_and_dashboard()

# Configure strict CORS for Whitelisted Origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {
        "message": "Welcome to the Data Platform Control Plane API Server",
        "status": "online",
        "version": "1.0.0"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "services": {
            "api": "online"
        }
    }

app.include_router(connections_router, prefix="/api/connections", tags=["connections"])
app.include_router(analytics_router, prefix="/api/analytics", tags=["analytics"])
app.include_router(billing_router, prefix="/api/billing", tags=["billing"])
app.include_router(dbt_router, prefix="/api/dbt", tags=["dbt"])
app.include_router(alerts_router, prefix="/api/alerts", tags=["alerts"])
app.include_router(ai_router, prefix="/api/ai", tags=["ai"])


