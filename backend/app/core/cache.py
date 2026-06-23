import os
import json
import functools
import asyncio
import redis
from typing import Optional
from fastapi.encoders import jsonable_encoder

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Global client cache
_redis_client = None

def get_redis_client() -> Optional[redis.Redis]:
    """Retrieve or initialize the Redis connection client.
    
    Fault-tolerant: Returns None if Redis is unreachable, allowing
    the system to bypass cache and query database directly.
    """
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        # socket_connect_timeout=1 to prevent long hangs on startup if offline
        _redis_client = redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=1)
        _redis_client.ping()
        print("[Cache] Successfully connected to Redis.")
        return _redis_client
    except Exception as e:
        print(f"[Cache] Redis unavailable (running without caching): {str(e)}")
        _redis_client = None
        return None

def cache_response(key_prefix: str, ttl: int = 30):
    """FastAPI Caching Decorator.
    
    Supports both sync and async endpoints. Serializes SQLAlchemy models
    using jsonable_encoder before caching.
    """
    def decorator(func):
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                tenant_id = kwargs.get("tenant_id")
                email = kwargs.get("email")
                identifier = tenant_id or email or "global"
                cache_key = f"{key_prefix}:{identifier}"
                
                client = get_redis_client()
                if client:
                    try:
                        cached_val = client.get(cache_key)
                        if cached_val:
                            print(f"[Cache] Hit for key: {cache_key}")
                            return json.loads(cached_val)
                    except Exception as e:
                        print(f"[Cache] Error reading key {cache_key}: {str(e)}")
                
                result = await func(*args, **kwargs)
                
                if client:
                    try:
                        serialized = json.dumps(jsonable_encoder(result))
                        client.setex(cache_key, ttl, serialized)
                        print(f"[Cache] Saved key: {cache_key} with TTL={ttl}s")
                    except Exception as e:
                        print(f"[Cache] Error saving key {cache_key}: {str(e)}")
                return result
            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                tenant_id = kwargs.get("tenant_id")
                email = kwargs.get("email")
                identifier = tenant_id or email or "global"
                cache_key = f"{key_prefix}:{identifier}"
                
                client = get_redis_client()
                if client:
                    try:
                        cached_val = client.get(cache_key)
                        if cached_val:
                            print(f"[Cache] Hit for key: {cache_key}")
                            return json.loads(cached_val)
                    except Exception as e:
                        print(f"[Cache] Error reading key {cache_key}: {str(e)}")
                
                result = func(*args, **kwargs)
                
                if client:
                    try:
                        serialized = json.dumps(jsonable_encoder(result))
                        client.setex(cache_key, ttl, serialized)
                        print(f"[Cache] Saved key: {cache_key} with TTL={ttl}s")
                    except Exception as e:
                        print(f"[Cache] Error saving key {cache_key}: {str(e)}")
                return result
            return sync_wrapper
    return decorator

def invalidate_cache(key_prefix: str, identifier: str):
    """Delete matching cache key to invalidate cache immediately."""
    client = get_redis_client()
    if client:
        cache_key = f"{key_prefix}:{identifier}"
        try:
            client.delete(cache_key)
            print(f"[Cache] Invalidated key: {cache_key}")
        except Exception as e:
            print(f"[Cache] Error invalidating key {cache_key}: {str(e)}")
