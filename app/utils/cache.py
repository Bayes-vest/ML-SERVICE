"""
Redis caching utilities
"""
import json
from typing import Optional, Any
import redis.asyncio as redis
from app.core.config import settings
from app.core.logging import app_logger


class RedisCache:
    """Redis cache manager"""
    
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
    
    async def connect(self):
        """Connect to Redis"""
        try:
            self.redis_client = await redis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis_client.ping()
            app_logger.info("Connected to Redis successfully")
        except Exception as e:
            app_logger.error(f"Failed to connect to Redis: {e}")
            raise
    
    async def disconnect(self):
        """Disconnect from Redis"""
        if self.redis_client:
            await self.redis_client.close()
            app_logger.info("Disconnected from Redis")
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            value = await self.redis_client.get(key)
            if value:
                return json.loads(value)
            return None
        except Exception as e:
            app_logger.error(f"Redis GET error for key {key}: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: int = None) -> bool:
        """Set value in cache"""
        try:
            serialized = json.dumps(value, default=str)
            if ttl:
                await self.redis_client.setex(key, ttl, serialized)
            else:
                await self.redis_client.set(key, serialized)
            return True
        except Exception as e:
            app_logger.error(f"Redis SET error for key {key}: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache"""
        try:
            await self.redis_client.delete(key)
            return True
        except Exception as e:
            app_logger.error(f"Redis DELETE error for key {key}: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        try:
            return await self.redis_client.exists(key) > 0
        except Exception as e:
            app_logger.error(f"Redis EXISTS error for key {key}: {e}")
            return False
    
    async def clear_pattern(self, pattern: str) -> int:
        """Clear all keys matching pattern"""
        try:
            keys = await self.redis_client.keys(pattern)
            if keys:
                return await self.redis_client.delete(*keys)
            return 0
        except Exception as e:
            app_logger.error(f"Redis CLEAR PATTERN error for {pattern}: {e}")
            return 0
    
    def get_cache_key(self, prefix: str, *args) -> str:
        """Generate cache key"""
        parts = [str(arg) for arg in args]
        return f"{prefix}:{':'.join(parts)}"
    
    async def get_prediction(self, symbol: str, risk_profile: str) -> Optional[dict]:
        """Get cached prediction"""
        key = self.get_cache_key("prediction", symbol, risk_profile)
        return await self.get(key)
    
    async def set_prediction(self, symbol: str, risk_profile: str, data: dict) -> bool:
        """Cache prediction"""
        key = self.get_cache_key("prediction", symbol, risk_profile)
        return await self.set(key, data, settings.PREDICTION_CACHE_TTL)
    
    async def get_stock_data(self, symbol: str, date: str) -> Optional[dict]:
        """Get cached stock data"""
        key = self.get_cache_key("stock_data", symbol, date)
        return await self.get(key)
    
    async def set_stock_data(self, symbol: str, date: str, data: dict) -> bool:
        """Cache stock data"""
        key = self.get_cache_key("stock_data", symbol, date)
        return await self.set(key, data, settings.CACHE_TTL)
    
    async def clear_predictions(self) -> int:
        """Clear all prediction caches"""
        return await self.clear_pattern("prediction:*")
    
    async def clear_stock_data(self, symbol: Optional[str] = None) -> int:
        """Clear stock data cache"""
        if symbol:
            return await self.clear_pattern(f"stock_data:{symbol}:*")
        return await self.clear_pattern("stock_data:*")


# Global cache instance
cache = RedisCache()
