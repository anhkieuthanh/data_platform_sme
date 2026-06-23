import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app
from app.core.database import SessionLocal
from app.models.tenant_workspace import TenantWorkspaceModel

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    db = SessionLocal()
    try:
        db.query(TenantWorkspaceModel).delete()
        db.commit()
    finally:
        db.close()

@patch("app.api.endpoints.billing.KeycloakService.create_tenant_group")
@patch("app.api.endpoints.billing.KeycloakService.add_user_to_tenant_group")
@patch("app.api.endpoints.billing.create_schema_if_not_exists")
@patch("app.api.endpoints.billing.MetabaseService.get_tenant_embed_url")
def test_checkout_endpoint(mock_metabase_embed, mock_schema_create, mock_kc_user_add, mock_kc_group_create):
    """Verify that the checkout endpoint returns a checkout redirection URL."""
    mock_schema_create.return_value = True
    payload = {
        "plan": "pro",
        "workspace_name": "Test Company Corp",
        "owner_email": "test-owner@example.com"
    }
    response = client.post("/api/billing/checkout", json=payload)
    assert response.status_code == 200
    res_data = response.json()
    assert "url" in res_data
    assert "billing_success=true" in res_data["url"]
    assert "tenant_id=" in res_data["url"]


@patch("app.api.endpoints.billing.KeycloakService.create_tenant_group")
@patch("app.api.endpoints.billing.KeycloakService.add_user_to_tenant_group")
@patch("app.api.endpoints.billing.create_schema_if_not_exists")
@patch("app.api.endpoints.billing.MetabaseService.get_tenant_embed_url")
def test_simulated_checkout_success(mock_metabase_embed, mock_schema_create, mock_kc_user_add, mock_kc_group_create, clean_db):
    """Test simulated checkout redirection triggers provisioning flow correctly."""
    mock_schema_create.return_value = True
    mock_metabase_embed.return_value = "http://mock-metabase/embed"
    
    email = "owner@test.com"
    workspace = "Test Workspace Ltd"
    plan = "pro"
    
    # Trigger redirection success endpoint
    response = client.get(
        f"/api/billing/simulate-success?email={email}&workspace={workspace}&plan={plan}",
        follow_redirects=False
    )
    
    # Assert RedirectResponse to frontend
    assert response.status_code == 307
    assert "billing_success=true" in response.headers["location"]
    
    # Assert resources were provisioned
    db = SessionLocal()
    try:
        ws = db.query(TenantWorkspaceModel).filter_by(owner_email=email).first()
        assert ws is not None
        assert ws.name == workspace
        assert ws.plan == plan
        assert ws.status == "active"
        
        # Verify mocked calls
        mock_kc_group_create.assert_called_once()
        mock_kc_user_add.assert_called_once_with(email, mock_kc_group_create.call_args[0][0])
        mock_schema_create.assert_called_once_with(ws.id)
    finally:
        db.close()

@patch("app.api.endpoints.billing.KeycloakService.create_tenant_group")
@patch("app.api.endpoints.billing.KeycloakService.add_user_to_tenant_group")
@patch("app.api.endpoints.billing.create_schema_if_not_exists")
@patch("app.api.endpoints.billing.MetabaseService.get_tenant_embed_url")
def test_stripe_webhook_completed(mock_metabase_embed, mock_schema_create, mock_kc_user_add, mock_kc_group_create, clean_db):
    """Test webhook endpoint handles checkout.session.completed event and provisions resources."""
    mock_schema_create.return_value = True
    
    webhook_payload = {
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_test_123",
                "customer": "cus_test_abc",
                "subscription": "sub_test_xyz",
                "customer_details": {
                    "email": "customer-webhook@example.com"
                },
                "metadata": {
                    "workspace_name": "Webhook Corp LLC",
                    "plan": "pro"
                }
            }
        }
    }
    
    response = client.post("/api/billing/webhook", json=webhook_payload)
    assert response.status_code == 200
    assert response.json() == {"status": "success"}
    
    # Verify DB state
    db = SessionLocal()
    try:
        ws = db.query(TenantWorkspaceModel).filter_by(owner_email="customer-webhook@example.com").first()
        assert ws is not None
        assert ws.name == "Webhook Corp LLC"
        assert ws.plan == "pro"
        assert ws.stripe_customer_id == "cus_test_abc"
        assert ws.stripe_subscription_id == "sub_test_xyz"
    finally:
        db.close()

def test_workspace_status_endpoint(clean_db):
    """Verify workspace status endpoint retrieves workspaces for user email."""
    # Seed workspace
    db = SessionLocal()
    try:
        ws1 = TenantWorkspaceModel(id="tenant_x1", name="WS 1", owner_email="user@test.com", plan="free_trial", status="active")
        ws2 = TenantWorkspaceModel(id="tenant_x2", name="WS 2", owner_email="user@test.com", plan="pro", status="past_due")
        db.add_all([ws1, ws2])
        db.commit()
    finally:
        db.close()
        
    response = client.get("/api/billing/workspace-status?email=user@test.com")
    assert response.status_code == 200
    res_data = response.json()
    assert len(res_data) == 2
    assert any(w["id"] == "tenant_x1" and w["plan"] == "free_trial" for w in res_data)
    assert any(w["id"] == "tenant_x2" and w["status"] == "past_due" for w in res_data)
