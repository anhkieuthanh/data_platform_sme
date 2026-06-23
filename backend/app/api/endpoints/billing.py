import os
import uuid
from fastapi import APIRouter, Depends, Request, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.tenant_workspace import TenantWorkspaceModel
from app.services.keycloak_service import KeycloakService
from app.services.gravitino_service import create_schema_if_not_exists
from app.services.metabase_service import MetabaseService
from pydantic import BaseModel
from app.core.cache import cache_response, invalidate_cache


# Try to import stripe, but handle gracefully if it fails (not in requirements.txt yet)
try:
    import stripe
except ImportError:
    stripe = None

router = APIRouter()

STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")

if stripe and STRIPE_API_KEY:
    stripe.api_key = STRIPE_API_KEY

class CheckoutPayload(BaseModel):
    plan: str
    workspace_name: str
    owner_email: str

@router.post("/checkout")
def create_checkout(payload: CheckoutPayload):
    """Create a checkout session."""
    # If Stripe keys are configured and library is installed, use real Stripe
    if stripe and STRIPE_API_KEY:
        try:
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': f"DataFlow {payload.plan.capitalize()} Plan",
                        },
                        'unit_amount': 2900 if payload.plan == 'pro' else 0,
                        'recurring': {'interval': 'month'} if payload.plan == 'pro' else None,
                    },
                    'quantity': 1,
                }],
                mode='subscription' if payload.plan == 'pro' else 'payment',
                success_url='http://localhost:5173/?billing_success=true',
                cancel_url='http://localhost:5173/?billing_cancel=true',
                customer_email=payload.owner_email,
                metadata={
                    "workspace_name": payload.workspace_name,
                    "plan": payload.plan,
                    "owner_email": payload.owner_email
                }
            )
            return {"url": session.url}
        except Exception as e:
            print(f"[Billing] Stripe session error: {str(e)}")
            # Fall back to simulated checkout url if Stripe fails

    # Simulated checkout redirection URL
    success_url = f"http://localhost:8000/api/billing/simulate-success?email={payload.owner_email}&workspace={payload.workspace_name}&plan={payload.plan}"
    return {
        "url": success_url,
        "simulated": True
    }

@router.get("/simulate-success")
def simulate_success(email: str, workspace: str, plan: str, db: Session = Depends(get_db)):
    """Simulates payment success by triggering the provisioning logic directly."""
    # Generate tenant ID
    tenant_id = f"tenant_{str(uuid.uuid4())[:8]}"
    
    success = provision_tenant_resources(
        tenant_id=tenant_id,
        workspace_name=workspace,
        owner_email=email,
        plan=plan,
        db=db
    )
    if success:
        # Redirect user back to frontend with success flag
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url=f"http://localhost:5173/?billing_success=true&tenant_id={tenant_id}")
    else:
        raise HTTPException(status_code=500, detail="Provisioning failed")

def provision_tenant_resources(tenant_id: str, workspace_name: str, owner_email: str, plan: str, db: Session, stripe_cust_id=None, stripe_sub_id=None) -> bool:
    """Helper engine to provision all system resources for a tenant."""
    try:
        print(f"[Provisioning] Starting auto-provisioning for tenant '{tenant_id}' ({workspace_name}) for owner '{owner_email}'...")
        
        # 1. Save workspace information to Database
        ws = TenantWorkspaceModel(
            id=tenant_id,
            name=workspace_name,
            owner_email=owner_email,
            plan=plan,
            status="active",
            stripe_customer_id=stripe_cust_id,
            stripe_subscription_id=stripe_sub_id
        )
        db.merge(ws)
        db.commit()
        print("[Provisioning] 1. Saved workspace metadata in PostgreSQL.")
        
        # 2. Create Keycloak Group & Assign User
        clean_tenant_id = tenant_id.replace("tenant_", "")
        KeycloakService.create_tenant_group(clean_tenant_id)
        KeycloakService.add_user_to_tenant_group(owner_email, clean_tenant_id)
        print("[Provisioning] 2. Configured Keycloak Group and user memberships.")
        
        # 3. Create Trino Iceberg Catalog Schema
        create_schema_if_not_exists(tenant_id)
        print("[Provisioning] 3. Created Trino Iceberg Catalog Schema.")
        
        # 4. Clone template Metabase Dashboard for tenant
        try:
            MetabaseService.get_tenant_embed_url(tenant_id, tenant_id)
            print("[Provisioning] 4. Cloned Metabase template dashboard and cards.")
        except Exception as me:
            print(f"[Provisioning] Metabase setup failed (ignoring for offline execution): {str(me)}")
            
        print(f"[Provisioning] Auto-provisioning successfully completed for tenant '{tenant_id}'.")
        invalidate_cache("workspace_status", owner_email)
        return True
    except Exception as e:
        print(f"[Provisioning] Fatal error during provisioning: {str(e)}")
        db.rollback()
        return False

@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Stripe Webhook handler."""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    event = None
    
    if stripe and STRIPE_WEBHOOK_SECRET and sig_header:
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, STRIPE_WEBHOOK_SECRET
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail="Invalid payload")
        except stripe.error.SignatureVerificationError as e:
            raise HTTPException(status_code=400, detail="Invalid signature")
    else:
        # Dry-run or local fallback processing when no stripe signature key is defined
        try:
            import json
            event = json.loads(payload.decode("utf-8"))
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")
            
    # Process the Stripe checkout session completed event
    event_type = event.get("type") if isinstance(event, dict) else event.type
    event_data = event.get("data") if isinstance(event, dict) else event.data
    
    if event_type == "checkout.session.completed":
        session = event_data.get("object") if isinstance(event_data, dict) else event_data.object
        metadata = session.get("metadata", {})
        owner_email = session.get("customer_details", {}).get("email") or metadata.get("owner_email")
        workspace_name = metadata.get("workspace_name", "My Workspace")
        plan = metadata.get("plan", "free_trial")
        
        tenant_id = f"tenant_{str(uuid.uuid4())[:8]}"
        stripe_cust_id = session.get("customer")
        stripe_sub_id = session.get("subscription")
        
        provision_tenant_resources(
            tenant_id=tenant_id,
            workspace_name=workspace_name,
            owner_email=owner_email,
            plan=plan,
            db=db,
            stripe_cust_id=stripe_cust_id,
            stripe_sub_id=stripe_sub_id
        )
        
    return {"status": "success"}

@router.post("/simulated-webhook")
def trigger_simulated_webhook(payload: CheckoutPayload, db: Session = Depends(get_db)):
    """Convenience endpoint to simulate a Stripe Webhook call for validation."""
    tenant_id = f"tenant_{str(uuid.uuid4())[:8]}"
    success = provision_tenant_resources(
        tenant_id=tenant_id,
        workspace_name=payload.workspace_name,
        owner_email=payload.owner_email,
        plan=payload.plan,
        db=db
    )
    if success:
        return {"status": "provisioned", "tenant_id": tenant_id}
    else:
        raise HTTPException(status_code=500, detail="Simulated provisioning failed")

@router.get("/workspace-status")
@cache_response("workspace_status", ttl=60)
def get_workspace_status(email: str, db: Session = Depends(get_db)):
    """Retrieve workspace list for a given user email."""
    workspaces = db.query(TenantWorkspaceModel).filter(TenantWorkspaceModel.owner_email == email).all()
    return [{
        "id": ws.id,
        "name": ws.name,
        "plan": ws.plan,
        "status": ws.status,
        "created_at": ws.created_at
    } for ws in workspaces]
