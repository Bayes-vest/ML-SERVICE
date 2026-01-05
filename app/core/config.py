"""
Configuration management for BayesVest ML Service
"""
import os
from typing import List, Dict, Any
from pydantic_settings import BaseSettings
from pydantic import Field, validator
import json


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # API Configuration
    API_HOST: str = Field(default="0.0.0.0", env="API_HOST")
    API_PORT: int = Field(default=8000, env="API_PORT")
    API_DEBUG: bool = Field(default=True, env="API_DEBUG")
    API_WORKERS: int = Field(default=4, env="API_WORKERS")
    
    # Alpha Vantage API
    ALPHA_VANTAGE_API_KEY: str = Field(..., env="ALPHA_VANTAGE_API_KEY")
    ALPHA_VANTAGE_BASE_URL: str = Field(
        default="https://www.alphavantage.co/query",
        env="ALPHA_VANTAGE_BASE_URL"
    )
    
    # Database
    DATABASE_URL: str = Field(..., env="DATABASE_URL")  # MongoDB connection string
    DATABASE_NAME: str = Field(default="bayesvest", env="DATABASE_NAME")
    
    # Redis
    REDIS_HOST: str = Field(default="localhost", env="REDIS_HOST")
    REDIS_PORT: int = Field(default=6379, env="REDIS_PORT")
    REDIS_DB: int = Field(default=0, env="REDIS_DB")
    REDIS_PASSWORD: str = Field(default="", env="REDIS_PASSWORD")
    CACHE_TTL: int = Field(default=3600, env="CACHE_TTL")
    PREDICTION_CACHE_TTL: int = Field(default=86400, env="PREDICTION_CACHE_TTL")
    
    # ML Configuration
    MODEL_RETRAIN_INTERVAL_DAYS: int = Field(default=7, env="MODEL_RETRAIN_INTERVAL_DAYS")
    PREDICTION_HORIZON_DAYS: int = Field(default=30, env="PREDICTION_HORIZON_DAYS")
    MIN_TRAINING_DATA_POINTS: int = Field(default=100, env="MIN_TRAINING_DATA_POINTS")
    
    # Stock Universe
    NIGERIAN_STOCKS: str = Field(..., env="NIGERIAN_STOCKS")
    US_STOCKS: str = Field(..., env="US_STOCKS")
    
    # Rate Limiting
    ALPHA_VANTAGE_CALLS_PER_MINUTE: int = Field(default=5, env="ALPHA_VANTAGE_CALLS_PER_MINUTE")
    ALPHA_VANTAGE_CALLS_PER_DAY: int = Field(default=500, env="ALPHA_VANTAGE_CALLS_PER_DAY")
    
    # Batch Processing
    BATCH_PREDICTION_TIME: str = Field(default="02:00", env="BATCH_PREDICTION_TIME")
    DATA_UPDATE_TIME: str = Field(default="01:00", env="DATA_UPDATE_TIME")
    
    # Risk Profiles
    RISK_PROFILES: str = Field(..., env="RISK_PROFILES")
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", env="LOG_LEVEL")
    LOG_FILE: str = Field(default="logs/bayesvest.log", env="LOG_FILE")
    LOG_ROTATION: str = Field(default="500 MB", env="LOG_ROTATION")
    LOG_RETENTION: str = Field(default="10 days", env="LOG_RETENTION")
    
    # CORS
    CORS_ORIGINS: str = Field(default="*", env="CORS_ORIGINS")
    CORS_ALLOW_CREDENTIALS: bool = Field(default=True, env="CORS_ALLOW_CREDENTIALS")
    CORS_ALLOW_METHODS: str = Field(default="*", env="CORS_ALLOW_METHODS")
    CORS_ALLOW_HEADERS: str = Field(default="*", env="CORS_ALLOW_HEADERS")
    
    # Environment
    ENVIRONMENT: str = Field(default="development", env="ENVIRONMENT")
    
    @validator("NIGERIAN_STOCKS", "US_STOCKS")
    def parse_stock_list(cls, v):
        """Parse comma-separated stock symbols"""
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v
    
    @validator("RISK_PROFILES")
    def parse_risk_profiles(cls, v):
        """Parse risk profiles JSON"""
        if isinstance(v, str):
            return json.loads(v)
        return v
    
    @validator("CORS_ORIGINS")
    def parse_cors_origins(cls, v):
        """Parse CORS origins"""
        if isinstance(v, str):
            if v == "*":
                return ["*"]
            return [s.strip() for s in v.split(",") if s.strip()]
        return v
    
    @property
    def all_stocks(self) -> List[str]:
        """Get all stocks in the universe"""
        return self.NIGERIAN_STOCKS + self.US_STOCKS
    
    @property
    def redis_url(self) -> str:
        """Get Redis connection URL"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()
