import pytest
import asyncio
from unittest.mock import MagicMock, patch
from fastapi import Request
from app.core.cache import cache_response, invalidate_cache, get_redis_client
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_get_redis_client():
    # Verify that get_redis_client returns a Redis client or None without crashing
    client = get_redis_client()
    # It might be None (if offline) or a redis.Redis client. Either is fine.
    # We just verify it doesn't raise an exception.
    assert client is None or hasattr(client, "ping")

def test_cache_decorator_sync_success():
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    
    call_count = 0
    
    @cache_response("test_sync", ttl=10)
    def my_func(tenant_id: str):
        nonlocal call_count
        call_count += 1
        return {"data": "ok", "calls": call_count}
        
    with patch("app.core.cache.get_redis_client", return_value=mock_redis):
        # First call: cache miss
        res1 = my_func(tenant_id="tenant_123")
        assert res1 == {"data": "ok", "calls": 1}
        mock_redis.get.assert_called_with("test_sync:tenant_123")
        mock_redis.setex.assert_called_once()
        
        # Second call: cache hit (mock returning cached value)
        mock_redis.get.return_value = '{"data": "ok", "calls": 1}'
        res2 = my_func(tenant_id="tenant_123")
        assert res2 == {"data": "ok", "calls": 1}
        # call_count should still be 1 because the underlying function wasn't executed again
        assert call_count == 1

@pytest.fixture
def anyio_backend():
    return "asyncio"

@pytest.mark.anyio
async def test_cache_decorator_async_success():
    mock_redis = MagicMock()
    mock_redis.get.return_value = None
    
    call_count = 0
    
    @cache_response("test_async", ttl=10)
    async def my_async_func(tenant_id: str):
        nonlocal call_count
        call_count += 1
        return {"data": "async_ok", "calls": call_count}
        
    with patch("app.core.cache.get_redis_client", return_value=mock_redis):
        # First call: cache miss
        res1 = await my_async_func(tenant_id="tenant_abc")
        assert res1 == {"data": "async_ok", "calls": 1}
        mock_redis.get.assert_called_with("test_async:tenant_abc")
        mock_redis.setex.assert_called_once()
        
        # Second call: cache hit
        mock_redis.get.return_value = '{"data": "async_ok", "calls": 1}'
        res2 = await my_async_func(tenant_id="tenant_abc")
        assert res2 == {"data": "async_ok", "calls": 1}
        assert call_count == 1

def test_cache_decorator_graceful_fallback():
    # Test that caching decorator bypasses Redis and doesn't fail when Redis throws an error
    mock_redis = MagicMock()
    mock_redis.get.side_effect = Exception("Redis connection lost")
    mock_redis.setex.side_effect = Exception("Redis write error")
    
    call_count = 0
    
    @cache_response("test_fallback", ttl=10)
    def my_func(tenant_id: str):
        nonlocal call_count
        call_count += 1
        return {"data": "fallback_ok", "calls": call_count}
        
    with patch("app.core.cache.get_redis_client", return_value=mock_redis):
        res1 = my_func(tenant_id="tenant_xyz")
        assert res1 == {"data": "fallback_ok", "calls": 1}
        # Function should execute normally despite Redis errors
        assert call_count == 1
        
        res2 = my_func(tenant_id="tenant_xyz")
        assert res2 == {"data": "fallback_ok", "calls": 2}
        # Function executes again since caching failed gracefully
        assert call_count == 2

def test_invalidate_cache():
    mock_redis = MagicMock()
    with patch("app.core.cache.get_redis_client", return_value=mock_redis):
        invalidate_cache("workspace_status", "test@example.com")
        mock_redis.delete.assert_called_once_with("workspace_status:test@example.com")

def test_workspace_status_endpoint_caching():
    # Test that workspace-status endpoint is integrated with cache
    from app.core.database import SessionLocal
    from app.models.tenant_workspace import TenantWorkspaceModel
    
    db = SessionLocal()
    test_email = "cache_test@example.com"
    try:
        db.query(TenantWorkspaceModel).filter(TenantWorkspaceModel.owner_email == test_email).delete()
        db.commit()
    finally:
        db.close()
        
    # We will mock the redis client to check caching logic at the route level
    mock_redis = MagicMock()
    # Mock cache miss first
    mock_redis.get.return_value = None
    
    try:
        with patch("app.core.cache.get_redis_client", return_value=mock_redis):
            # Call the endpoint
            response = client.get(f"/api/billing/workspace-status?email={test_email}")
            assert response.status_code == 200
            assert response.json() == []
            
            # Verify it attempted to read and write to Redis
            mock_redis.get.assert_called_with(f"workspace_status:{test_email}")
            mock_redis.setex.assert_called_once()
            
            # Now verify invalidation when provisioning simulated webhook
            mock_redis.reset_mock()
            payload = {
                "plan": "free_trial",
                "workspace_name": "Test Cache WS",
                "owner_email": test_email
            }
            response = client.post("/api/billing/simulated-webhook", json=payload)
            assert response.status_code == 200
            
            # Verify it invalidated the cache
            mock_redis.delete.assert_called_with(f"workspace_status:{test_email}")
    finally:
        db = SessionLocal()
        db.query(TenantWorkspaceModel).filter(TenantWorkspaceModel.owner_email == test_email).delete()
        db.commit()
        db.close()
