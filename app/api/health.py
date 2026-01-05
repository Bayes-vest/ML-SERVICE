"""
Health check and utility API endpoints (MongoDB version)
"""
from fastapi import APIRouter
from datetime import datetime

from app.schemas.predictions import HealthResponse
from app.utils.cache import cache
from app.core.logging import app_logger
from app.db.session import Database

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint
    
    Returns:
        Health status of all services
    """
    timestamp = datetime.utcnow()
    
    # Check MongoDB
    try:
        await Database.client.admin.command('ping')
        database_status = "healthy"
    except Exception as e:
        app_logger.error(f"MongoDB health check failed: {e}")
        database_status = "unhealthy"
    
    # Check Redis
    try:
        await cache.redis_client.ping()
        redis_status = "healthy"
    except Exception as e:
        app_logger.error(f"Redis health check failed: {e}")
        redis_status = "unhealthy"
    
    # Overall status
    if database_status == "healthy" and redis_status == "healthy":
        status = "healthy"
    else:
        status = "degraded"
    
    return HealthResponse(
        status=status,
        timestamp=timestamp,
        version="1.0.0",
        database=database_status,
        redis=redis_status,
        alpha_vantage="not_checked"
    )


@router.get("/ping")
async def ping():
    """Simple ping endpoint"""
    return {"message": "pong", "timestamp": datetime.utcnow()}
