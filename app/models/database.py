"""
MongoDB models for BayesVest ML Service using Beanie ODM
"""
from datetime import datetime
from typing import Optional, Dict, Any, List
from beanie import Document
from pydantic import Field
from enum import Enum


class MarketEnum(str, Enum):
    """Market types"""
    NIGERIAN = "nigerian"
    US = "us"


class RecommendationEnum(str, Enum):
    """Recommendation types"""
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


class StockData(Document):
    """Historical stock price data"""
    symbol: str
    market: MarketEnum
    date: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    adjusted_close: Optional[float] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "stock_data"
        indexes = [
            "symbol",
            "market",
            "date",
            [("symbol", 1), ("date", 1)],  # Compound index
            [("market", 1), ("date", 1)],
        ]


class Prediction(Document):
    """Stock predictions"""
    symbol: str
    market: MarketEnum
    prediction_date: datetime
    target_date: datetime
    
    # Price predictions
    predicted_price: float
    price_lower_bound: float
    price_upper_bound: float
    
    # Direction prediction
    predicted_direction: str  # up, down, neutral
    direction_confidence: float
    
    # Statistical indicators
    volatility: Optional[float] = None
    momentum_score: Optional[float] = None
    rsi: Optional[float] = None
    moving_avg_20: Optional[float] = None
    moving_avg_50: Optional[float] = None
    
    # Model metadata
    model_version: Optional[str] = None
    model_confidence: float
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "predictions"
        indexes = [
            "symbol",
            "prediction_date",
            [("symbol", 1), ("prediction_date", -1)],
            [("symbol", 1), ("target_date", 1)],
        ]


class Recommendation(Document):
    """Risk-adjusted recommendations"""
    prediction_id: str  # Reference to Prediction document ID
    symbol: str
    
    # Risk profile
    risk_profile: str
    
    # Recommendation
    action: RecommendationEnum
    confidence: float
    position_size: Optional[float] = None
    
    # Reasoning
    reasoning: str
    factors: Dict[str, Any] = {}
    
    # Validity
    valid_from: datetime
    valid_until: datetime
    is_active: bool = True
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "recommendations"
        indexes = [
            "symbol",
            "prediction_id",
            "is_active",
            [("symbol", 1), ("is_active", 1)],
            [("risk_profile", 1), ("is_active", 1)],
        ]


class ModelMetadata(Document):
    """ML model training metadata"""
    symbol: str
    model_type: str
    version: str
    
    # Training info
    training_date: datetime
    training_data_start: Optional[datetime] = None
    training_data_end: Optional[datetime] = None
    training_samples: Optional[int] = None
    
    # Performance metrics
    mae: Optional[float] = None
    rmse: Optional[float] = None
    mape: Optional[float] = None
    r2_score: Optional[float] = None
    
    # Model parameters
    parameters: Dict[str, Any] = {}
    
    # Status
    is_active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Settings:
        name = "model_metadata"
        indexes = [
            "symbol",
            "is_active",
            [("symbol", 1), ("is_active", 1)],
        ]


class APILog(Document):
    """API request logs for rate limiting and monitoring"""
    service: str  # alpha_vantage, etc.
    endpoint: str
    symbol: Optional[str] = None
    request_time: datetime = Field(default_factory=datetime.utcnow)
    response_code: Optional[int] = None
    response_time_ms: Optional[float] = None
    error_message: Optional[str] = None
    
    class Settings:
        name = "api_logs"
        indexes = [
            "service",
            "request_time",
            [("service", 1), ("request_time", -1)],
        ]
