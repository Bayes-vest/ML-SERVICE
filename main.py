"""
BayesVest ML Service - Main Application
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import app_logger
from app.db.session import init_db, close_db
from app.utils.cache import cache
from app.api import predictions, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan events
    Handles startup and shutdown
    """
    # Startup
    app_logger.info("Starting BayesVest ML Service...")
    
    # Initialize MongoDB
    try:
        await init_db()
        app_logger.info("MongoDB initialized")
    except Exception as e:
        app_logger.error(f"MongoDB initialization failed: {e}")
    
    # Connect to Redis
    try:
        await cache.connect()
        app_logger.info("Redis connected")
    except Exception as e:
        app_logger.error(f"Redis connection failed: {e}")
    
    app_logger.info("BayesVest ML Service started successfully")
    
    yield
    
    # Shutdown
    app_logger.info("Shutting down BayesVest ML Service...")
    
    try:
        await cache.disconnect()
        app_logger.info("Redis disconnected")
    except Exception as e:
        app_logger.error(f"Redis disconnect error: {e}")
    
    try:
        await close_db()
        app_logger.info("MongoDB disconnected")
    except Exception as e:
        app_logger.error(f"MongoDB disconnect error: {e}")
    
    app_logger.info("BayesVest ML Service shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="BayesVest ML Service",
    description="Machine Learning API for stock predictions and investment recommendations",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router)
app.include_router(predictions.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "BayesVest ML Service",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.API_DEBUG,
        workers=1 if settings.API_DEBUG else settings.API_WORKERS
    )
