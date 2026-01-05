"""
Data fetcher service for scheduled batch operations (MongoDB version)
"""
import asyncio
from datetime import datetime, timedelta
from typing import List

from app.core.config import settings
from app.core.logging import app_logger
from app.services.alpha_vantage import AlphaVantageClient
from app.services.prediction_engine import prediction_engine
from app.services.recommendation_engine import recommendation_engine
from app.models.database import StockData, MarketEnum
from app.schemas.predictions import RiskProfile
from app.utils.cache import cache


class DataFetcher:
    """Fetch and store stock data from Alpha Vantage"""
    
    def __init__(self):
        self.av_client = AlphaVantageClient()
    
    async def fetch_stock_data(self, symbol: str, market: MarketEnum):
        """
        Fetch historical data for a stock
        
        Args:
            symbol: Stock symbol
            market: Market (nigerian or us)
        """
        try:
            app_logger.info(f"Fetching data for {symbol}")
            
            async with self.av_client as client:
                # Get daily data
                time_series = await client.get_daily_data(
                    symbol=symbol,
                    outputsize="full"
                )
                
                # Convert to list of documents
                stored_count = 0
                for date_str, values in time_series.items():
                    date_obj = datetime.strptime(date_str, '%Y-%m-%d')
                    
                    # Check if already exists
                    existing = await StockData.find_one(
                        StockData.symbol == symbol,
                        StockData.date == date_obj
                    )
                    
                    if not existing:
                        stock_data = StockData(
                            symbol=symbol,
                            market=market,
                            date=date_obj,
                            open=float(values.get('1. open', 0)),
                            high=float(values.get('2. high', 0)),
                            low=float(values.get('3. low', 0)),
                            close=float(values.get('4. close', 0)),
                            volume=float(values.get('6. volume', 0)),
                            adjusted_close=float(values.get('5. adjusted close', 0))
                        )
                        await stock_data.insert()
                        stored_count += 1
                
                app_logger.info(
                    f"Stored {stored_count} new data points for {symbol}"
                )
                
                return True
                
        except Exception as e:
            app_logger.error(f"Error fetching data for {symbol}: {e}")
            return False
    
    async def update_all_stocks(self):
        """
        Update data for all stocks in the universe
        This should run daily
        """
        app_logger.info("Starting daily data update for all stocks")
        
        all_stocks = [
            (symbol, MarketEnum.NIGERIAN)
            for symbol in settings.NIGERIAN_STOCKS
        ] + [
            (symbol, MarketEnum.US)
            for symbol in settings.US_STOCKS
        ]
        
        success_count = 0
        fail_count = 0
        
        for symbol, market in all_stocks:
            success = await self.fetch_stock_data(symbol, market)
            if success:
                success_count += 1
            else:
                fail_count += 1
            
            # Small delay to respect rate limits
            await asyncio.sleep(1)
        
        app_logger.info(
            f"Daily data update complete: {success_count} succeeded, "
            f"{fail_count} failed"
        )
        
        return success_count, fail_count


class BatchPredictionService:
    """Generate predictions for all stocks in batch"""
    
    async def generate_all_predictions(self):
        """
        Generate predictions for all stocks
        This should run daily after data update
        """
        app_logger.info("Starting batch prediction generation")
        
        all_stocks = settings.all_stocks
        success_count = 0
        fail_count = 0
        
        # Generate for each risk profile
        risk_profiles = [
            RiskProfile.CONSERVATIVE,
            RiskProfile.MODERATE,
            RiskProfile.AGGRESSIVE,
            RiskProfile.VERY_AGGRESSIVE
        ]
        
        for symbol in all_stocks:
            for risk_profile in risk_profiles:
                try:
                    # Generate prediction
                    prediction_data = await prediction_engine.generate_prediction(
                        symbol=symbol,
                        horizon_days=30
                    )
                    
                    if not prediction_data:
                        fail_count += 1
                        continue
                    
                    # Save prediction
                    prediction_id = await prediction_engine.save_prediction(
                        prediction_data
                    )
                    
                    # Generate recommendation
                    recommendation_data = recommendation_engine.generate_recommendation(
                        prediction_data=prediction_data,
                        risk_profile=risk_profile,
                        db=None  # Not needed for MongoDB
                    )
                    
                    # Save recommendation
                    if prediction_id:
                        await recommendation_engine.save_recommendation(
                            prediction_id=prediction_id,
                            symbol=symbol,
                            recommendation_data=recommendation_data,
                            risk_profile=risk_profile
                        )
                    
                    success_count += 1
                    
                except Exception as e:
                    app_logger.error(
                        f"Error generating prediction for {symbol} "
                        f"({risk_profile.value}): {e}"
                    )
                    fail_count += 1
        
        # Clear old prediction cache
        await cache.clear_predictions()
        
        app_logger.info(
            f"Batch prediction complete: {success_count} succeeded, "
            f"{fail_count} failed"
        )
        
        return success_count, fail_count


# Global instances
data_fetcher = DataFetcher()
batch_prediction_service = BatchPredictionService()


# Scheduler functions
async def daily_data_update():
    """Daily data update job"""
    app_logger.info("Running daily data update job")
    await data_fetcher.update_all_stocks()


async def daily_batch_predictions():
    """Daily batch prediction job"""
    app_logger.info("Running daily batch prediction job")
    await batch_prediction_service.generate_all_predictions()
