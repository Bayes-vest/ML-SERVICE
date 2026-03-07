"""
Prediction API endpoints (MongoDB version)
"""
from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import List
from datetime import datetime

from app.schemas.predictions import (
    PredictionRequest,
    PredictionResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
    StockListRequest,
    StockListResponse,
    StockInfo,
    PriceData,
    TechnicalIndicators,
    PricePrediction,
    RecommendationResponse,
    RiskProfile
)
from app.services.prediction_engine import prediction_engine
from app.services.recommendation_engine import recommendation_engine
from app.models.database import StockData, MarketEnum
from app.core.config import settings
from app.core.logging import app_logger
from app.utils.cache import cache

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.post("/predict", response_model=PredictionResponse)
async def get_prediction(request: PredictionRequest):
    """
    Get investment prediction and recommendation for a stock
    
    Args:
        request: Prediction request with symbol and risk profile
    
    Returns:
        Complete prediction with recommendation
    """
    try:
        symbol = request.symbol.upper()
        
        # Check cache first for Prophet data
        prediction_data = await cache.get_prophet_prediction(symbol)
        prediction_id = None
        
        if not prediction_data:
            # Generate new prediction
            prediction_data = await prediction_engine.generate_prediction(
                symbol=symbol,
                horizon_days=request.investment_horizon_days
            )
            
            if not prediction_data:
                raise HTTPException(
                    status_code=404,
                    detail=f"Unable to generate prediction for {symbol}. Insufficient data."
                )
            
            # Save prediction to database
            prediction_id = await prediction_engine.save_prediction(prediction_data)
            
            # Cache the Prophet data
            cache_data = prediction_data.copy()
            if 'prediction_date' in cache_data and hasattr(cache_data['prediction_date'], 'isoformat'):
                cache_data['prediction_date'] = cache_data['prediction_date'].isoformat()
            if 'target_date' in cache_data and hasattr(cache_data['target_date'], 'isoformat'):
                cache_data['target_date'] = cache_data['target_date'].isoformat()
            await cache.set_prophet_prediction(symbol, cache_data)
        else:
            app_logger.info(f"Serving cached Prophet data for {symbol}")
            # Restore datetime objects
            if 'prediction_date' in prediction_data and isinstance(prediction_data['prediction_date'], str):
                prediction_data['prediction_date'] = datetime.fromisoformat(prediction_data['prediction_date'])
            if 'target_date' in prediction_data and isinstance(prediction_data['target_date'], str):
                prediction_data['target_date'] = datetime.fromisoformat(prediction_data['target_date'])
        
        # Generate recommendation dynamically (FAST, 0.002s execution)
        recommendation_data = recommendation_engine.generate_recommendation(
            prediction_data=prediction_data,
            risk_profile=request.risk_profile,
            db=None,  # Not needed for MongoDB
            persona={
                "age_range": request.age_range,
                "salary_range": request.salary_range,
                "income_sources": request.income_sources,
                "wealth_bracket": request.wealth_bracket,
                "risk_ability": request.risk_ability
            }
        )
        
        # Save recommendation
        if prediction_id:
            await recommendation_engine.save_recommendation(
                prediction_id=prediction_id,
                symbol=symbol,
                recommendation_data=recommendation_data,
                risk_profile=request.risk_profile
            )
        
        # Get current price data
        latest_stock_data = await StockData.find_one(
            StockData.symbol == symbol,
            sort=[("date", -1)]  # Sort by date descending
        )
        
        if not latest_stock_data:
            raise HTTPException(
                status_code=404,
                detail=f"No price data found for {symbol}"
            )
        
        # Build response
        response = PredictionResponse(
            symbol=symbol,
            market=latest_stock_data.market.value,
            prediction_date=prediction_data['prediction_date'],
            target_date=prediction_data['target_date'],
            current_price=PriceData(
                current_price=latest_stock_data.close,
                open=latest_stock_data.open,
                high=latest_stock_data.high,
                low=latest_stock_data.low,
                volume=latest_stock_data.volume,
                date=latest_stock_data.date
            ),
            indicators=TechnicalIndicators(**prediction_data['indicators']),
           prediction=PricePrediction(
                predicted_price=prediction_data['predicted_price'],
                lower_bound=prediction_data['lower_bound'],
                upper_bound=prediction_data['upper_bound'],
                confidence=prediction_data['model_confidence'],
                direction=prediction_data['direction'],
                direction_confidence=prediction_data['direction_confidence'],
                
                # BAYESIAN FIELDS
                bayesian_confidence=prediction_data.get('bayesian_confidence'),
                bayesian_lower_bound=prediction_data.get('bayesian_lower_bound'),
                bayesian_upper_bound=prediction_data.get('bayesian_upper_bound'),
                credible_interval_lower=prediction_data.get('credible_interval_lower'),
                credible_interval_upper=prediction_data.get('credible_interval_upper'),
                prior_accuracy=prediction_data.get('prior_accuracy'),
                likelihood_score=prediction_data.get('likelihood_score')
            ),
            recommendation=RecommendationResponse(**recommendation_data),
            model_version="prophet-1.0",
            last_updated=datetime.utcnow()
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.error(f"Error in get_prediction: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", response_model=BatchPredictionResponse)
async def get_batch_predictions(request: BatchPredictionRequest):
    """
    Get predictions for multiple stocks
    
    Args:
        request: Batch prediction request
    
    Returns:
        Batch predictions
    """
    try:
        predictions = []
        
        for symbol in request.symbols:
            try:
                pred_request = PredictionRequest(
                    symbol=symbol,
                    risk_profile=request.risk_profile,
                    age_range=request.age_range,
                    salary_range=request.salary_range,
                    income_sources=request.income_sources,
                    wealth_bracket=request.wealth_bracket,
                    risk_ability=request.risk_ability
                )
                prediction = await get_prediction(pred_request)
                predictions.append(prediction)
            except Exception as e:
                app_logger.warning(f"Failed to get prediction for {symbol}: {e}")
                continue
        
        return BatchPredictionResponse(
            predictions=predictions,
            total=len(predictions),
            generated_at=datetime.utcnow()
        )
        
    except Exception as e:
        app_logger.error(f"Error in get_batch_predictions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stocks", response_model=StockListResponse)
async def list_stocks(market: str = "all"):
    """
    List available stocks in the universe
    
    Args:
        market: Market filter (all, nigerian, us)
    
    Returns:
        List of available stocks
    """
    try:
        stocks = []
        
        if market == "all":
            symbols = settings.all_stocks
            stocks_info = [
                StockInfo(
                    symbol=s,
                    market="nigerian" if s in settings.NIGERIAN_STOCKS else "us"
                )
                for s in symbols
            ]
        elif market == "nigerian":
            stocks_info = [
                StockInfo(symbol=s, market="nigerian")
                for s in settings.NIGERIAN_STOCKS
            ]
        elif market == "us":
            stocks_info = [
                StockInfo(symbol=s, market="us")
                for s in settings.US_STOCKS
            ]
        else:
            raise HTTPException(status_code=400, detail="Invalid market parameter")
        
        return StockListResponse(
            stocks=stocks_info,
            total=len(stocks_info),
            market=market
        )
        
    except HTTPException:
        raise
    except Exception as e:
        app_logger.error(f"Error in list_stocks: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/cache/clear")
async def clear_prediction_cache():
    """Clear all prediction caches"""
    try:
        count = await cache.clear_predictions()
        return {"message": f"Cleared {count} cached predictions"}
    except Exception as e:
        app_logger.error(f"Error clearing cache: {e}")
        raise HTTPException(status_code=500, detail=str(e))
