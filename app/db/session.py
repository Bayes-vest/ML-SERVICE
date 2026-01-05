"""
MongoDB connection and initialization using Beanie ODM
"""
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from typing import Optional

from app.core.config import settings
from app.core.logging import app_logger
from app.models.database import (
    StockData,
    Prediction,
    Recommendation,
    ModelMetadata,
    APILog
)


class Database:
    """MongoDB database manager"""
    
    client: Optional[AsyncIOMotorClient] = None
    
    @classmethod
    async def connect_db(cls):
        """Connect to MongoDB and initialize Beanie"""
        try:
            # Create Motor client
            cls.client = AsyncIOMotorClient(settings.DATABASE_URL)
            
            # Initialize Beanie with document models
            await init_beanie(
                database=cls.client[settings.DATABASE_NAME],
                document_models=[
                    StockData,
                    Prediction,
                    Recommendation,
                    ModelMetadata,
                    APILog
                ]
            )
            
            app_logger.info(f"Connected to MongoDB database: {settings.DATABASE_NAME}")
            
        except Exception as e:
            app_logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    @classmethod
    async def close_db(cls):
        """Close database connection"""
        if cls.client:
            cls.client.close()
            app_logger.info("MongoDB connection closed")


# Convenience functions for backwards compatibility
async def init_db():
    """Initialize database connection"""
    await Database.connect_db()


async def close_db():
    """Close database connection"""
    await Database.close_db()


# Database dependency (not needed with Beanie but kept for consistency)
async def get_db():
    """
    Database dependency - not actually used with Beanie
    since Beanie handles connections automatically.
    Kept for API signature compatibility.
    """
    yield None
