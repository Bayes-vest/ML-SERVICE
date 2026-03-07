"""
Pydantic schemas for API requests and responses
"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from enum import Enum


class MarketType(str, Enum):
    """Market types"""
    NIGERIAN = "nigerian"
    US = "us"
    ALL = "all"


class RiskProfile(str, Enum):
    """Risk profile types"""
    CONSERVATIVE = "conservative"
    MODERATE = "moderate"
    AGGRESSIVE = "aggressive"
    VERY_AGGRESSIVE = "very_aggressive"


class RecommendationType(str, Enum):
    """Recommendation types"""
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


class DirectionType(str, Enum):
    """Price direction"""
    UP = "up"
    DOWN = "down"
    NEUTRAL = "neutral"


# Request Schemas
class PredictionRequest(BaseModel):
    """Request for stock prediction"""
    symbol: str = Field(..., description="Stock symbol")
    risk_profile: RiskProfile = Field(..., description="User's risk profile")
    investment_horizon_days: int = Field(default=30, ge=1, le=365, description="Investment horizon in days")
    
    # Deep Persona Fields for Beginner Explanations
    age_range: Optional[str] = None
    salary_range: Optional[str] = None
    income_sources: Optional[List[str]] = None
    wealth_bracket: Optional[str] = None
    risk_ability: Optional[str] = None
    
    @validator('symbol')
    def validate_symbol(cls, v):
        return v.upper().strip()


class BatchPredictionRequest(BaseModel):
    """Request for batch predictions"""
    symbols: List[str] = Field(..., description="List of stock symbols")
    market: Optional[MarketType] = Field(None, description="Filter by market")
    risk_profile: RiskProfile = Field(..., description="User's risk profile")
    
    # Deep Persona Fields for Beginner Explanations
    age_range: Optional[str] = None
    salary_range: Optional[str] = None
    income_sources: Optional[List[str]] = None
    wealth_bracket: Optional[str] = None
    risk_ability: Optional[str] = None


class StockListRequest(BaseModel):
    """Request for stock list"""
    market: MarketType = Field(default=MarketType.ALL, description="Market filter")
    search: Optional[str] = Field(None, description="Search query")


# Response Schemas
class StockInfo(BaseModel):
    """Stock information"""
    symbol: str
    market: str
    name: Optional[str] = None
    sector: Optional[str] = None
    
    class Config:
        from_attributes = True


class PriceData(BaseModel):
    """Current price data"""
    current_price: float
    open: float
    high: float
    low: float
    volume: float
    date: datetime
    
    class Config:
        from_attributes = True


class TechnicalIndicators(BaseModel):
    """Technical analysis indicators"""
    rsi: Optional[float] = None
    moving_avg_20: Optional[float] = None
    moving_avg_50: Optional[float] = None
    volatility: Optional[float] = None
    momentum_score: Optional[float] = None


class PricePrediction(BaseModel):
    """Price prediction details"""
    predicted_price: float
    lower_bound: float
    upper_bound: float
    confidence: float
    direction: DirectionType
    direction_confidence: float
    
    # BAYESIAN ADDITIONS
    bayesian_confidence: Optional[float] = None
    bayesian_lower_bound: Optional[float] = None
    bayesian_upper_bound: Optional[float] = None
    credible_interval_lower: Optional[float] = None
    credible_interval_upper: Optional[float] = None
    prior_accuracy: Optional[float] = None
    likelihood_score: Optional[float] = None


class BeginnerExplanation(BaseModel):
    """Beginner-friendly explanation for users without trading experience"""
    emoji: str
    title: str
    simple_explanation: str
    what_it_means: str
    price_prediction: str
    confidence_level: str
    confidence_emoji: str
    money_advice: str
    next_steps: List[str]
    risk_warning: str
    disclaimer: str


class RecommendationResponse(BaseModel):
    """Investment recommendation"""
    action: RecommendationType
    confidence: float
    position_size: Optional[float] = None
    reasoning: str
    factors: Dict[str, Any]
    valid_until: datetime
    beginner_explanation: Optional[BeginnerExplanation] = None


class PredictionResponse(BaseModel):
    """Complete prediction response"""
    symbol: str
    market: str
    prediction_date: datetime
    target_date: datetime
    
    # Current data
    current_price: PriceData
    
    # Technical indicators
    indicators: TechnicalIndicators
    
    # Prediction
    prediction: PricePrediction
    
    # Recommendation
    recommendation: RecommendationResponse
    
    # Metadata
    model_version: str
    last_updated: datetime


class BatchPredictionResponse(BaseModel):
    """Batch prediction response"""
    predictions: List[PredictionResponse]
    total: int
    generated_at: datetime


class StockListResponse(BaseModel):
    """Stock list response"""
    stocks: List[StockInfo]
    total: int
    market: str


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: datetime
    version: str
    database: str
    redis: str
    alpha_vantage: str


class ErrorResponse(BaseModel):
    """Error response"""
    error: str
    message: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# User Profile Schema (for future use with Node.js backend)
class UserProfile(BaseModel):
    """User investment profile"""
    user_id: str
    risk_profile: RiskProfile
    investment_goals: List[str]
    investment_horizon_days: int
    max_position_size: float
    preferred_markets: List[MarketType]