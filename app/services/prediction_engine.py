"""
Stock prediction engine using Prophet and statistical analysis (MongoDB version)
"""
import pandas as pd
import numpy as np
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional
from prophet import Prophet

from app.core.config import settings
from app.core.logging import app_logger
from app.services.technical_analysis import TechnicalAnalysis
from app.models.database import StockData, Prediction, ModelMetadata
from app.schemas.predictions import DirectionType
from app.services.bayesian_analysis import bayesian_analyzer


class PredictionEngine:
    """Stock prediction engine"""
    
    def __init__(self):
        self.tech_analysis = TechnicalAnalysis()
    
    async def prepare_data(self, symbol: str) -> Optional[pd.DataFrame]:
        """
        Prepare stock data for Prophet
        
        Args:
            symbol: Stock symbol
        
        Returns:
            DataFrame with 'ds' (date) and 'y' (price) columns for Prophet
        """
        try:
            # Fetch historical data from MongoDB
            stock_data = await StockData.find(
                StockData.symbol == symbol
            ).sort(+StockData.date).to_list()
            
            if not stock_data or len(stock_data) < settings.MIN_TRAINING_DATA_POINTS:
                app_logger.warning(
                    f"Insufficient data for {symbol}: {len(stock_data) if stock_data else 0} points"
                )
                return None
            
            # Convert to DataFrame
            df = pd.DataFrame([
                {
                    'ds': data.date,
                    'y': data.close,
                    'close': data.close,  # Needed for technical analysis
                    'open': data.open,
                    'high': data.high,
                    'low': data.low,
                    'volume': data.volume
                }
                for data in stock_data
            ])

            
            app_logger.info(f"Prepared {len(df)} data points for {symbol}")
            return df
            
        except Exception as e:
            app_logger.error(f"Error preparing data for {symbol}: {e}")
            return None
    
    def train_model(self, df: pd.DataFrame) -> Optional[Prophet]:
        """
        Train Prophet model
        
        Args:
            df: DataFrame with historical data
        
        Returns:
            Trained Prophet model
        """
        try:
            # Initialize Prophet with custom parameters
            model = Prophet(
                daily_seasonality=True,
                weekly_seasonality=True,
                yearly_seasonality=True,
                changepoint_prior_scale=0.05,
                seasonality_prior_scale=10.0,
                interval_width=0.95,
            )
            
            # Fit model
            model.fit(df[['ds', 'y']])
            
            app_logger.info("Prophet model trained successfully")
            return model
            
        except Exception as e:
            app_logger.error(f"Error training model: {e}")
            return None
    
    def predict_price(
        self,
        model: Prophet,
        horizon_days: int
    ) -> Tuple[pd.DataFrame, Dict[str, float]]:
        """
        Predict future prices
        
        Args:
            model: Trained Prophet model
            horizon_days: Number of days to predict
        
        Returns:
            Tuple of (forecast DataFrame, prediction summary)
        """
        # Create future dates
        future = model.make_future_dataframe(periods=horizon_days)
        
        # Make prediction
        forecast = model.predict(future)
        
        # Get last prediction (target date)
        last_pred = forecast.iloc[-1]
        
        prediction_summary = {
            'predicted_price': float(last_pred['yhat']),
            'lower_bound': float(last_pred['yhat_lower']),
            'upper_bound': float(last_pred['yhat_upper']),
            'confidence_range': float(last_pred['yhat_upper'] - last_pred['yhat_lower'])
        }
        
        return forecast, prediction_summary
    
    def calculate_direction_confidence(
        self,
        current_price: float,
        predicted_price: float,
        confidence_range: float
    ) -> Tuple[DirectionType, float]:
        """
        Calculate predicted direction and confidence
        
        Args:
            current_price: Current stock price
            predicted_price: Predicted price
            confidence_range: Width of confidence interval
        
        Returns:
            Tuple of (direction, confidence_score)
        """
        price_change = predicted_price - current_price
        price_change_pct = price_change / current_price
        
        # Determine direction
        if price_change_pct > 0.02:
            direction = DirectionType.UP
        elif price_change_pct < -0.02:
            direction = DirectionType.DOWN
        else:
            direction = DirectionType.NEUTRAL
        
        # Calculate confidence
        change_magnitude = abs(price_change_pct)
        relative_range = confidence_range / current_price
        
        confidence = min(change_magnitude / (relative_range + 0.01), 1.0)
        
        return direction, confidence
    
    async def generate_prediction(
        self,
        symbol: str,
        horizon_days: int
    ) -> Optional[Dict]:
        """
        Generate complete prediction for a stock
        
        Args:
            symbol: Stock symbol
            horizon_days: Prediction horizon in days
        
        Returns:
            Prediction dictionary or None if failed
        """
        try:
            # Prepare data
            df = await self.prepare_data(symbol)
            if df is None or len(df) == 0:
                return None
            
            # Calculate technical indicators
            indicators = self.tech_analysis.calculate_all_indicators(df)
            
            # Train model (offloaded to thread to prevent blocking the event loop)
            model = await asyncio.to_thread(self.train_model, df)
            if model is None:
                return None
            
            # Make prediction (offloaded to thread)
            forecast, pred_summary = await asyncio.to_thread(self.predict_price, model, horizon_days)
            
            # Get current price
            current_price = float(df['y'].iloc[-1])
            
            # Calculate direction and confidence
            direction, direction_confidence = self.calculate_direction_confidence(
                current_price,
                pred_summary['predicted_price'],
                pred_summary['confidence_range']
            )
            
            # Calculate model confidence
            model_confidence = self.evaluate_model_accuracy(model, df)
            
            # Apply Bayesian analysis (THIS IS THE REAL BAYES THEOREM!)
            bayesian_results = await bayesian_analyzer.update_prediction_confidence(
                symbol=symbol,
                prophet_prediction=pred_summary['predicted_price'],
                prophet_confidence=model_confidence,
                current_price=current_price,
                volatility=indicators.get('volatility', 0.25)
            )
            
            prediction = {
                'symbol': symbol,
                'prediction_date': datetime.utcnow(),
                'target_date': datetime.utcnow() + timedelta(days=horizon_days),
                'current_price': current_price,
                'predicted_price': pred_summary['predicted_price'],
                'lower_bound': pred_summary['lower_bound'],
                'upper_bound': pred_summary['upper_bound'],
                'direction': direction.value,
                'direction_confidence': direction_confidence,
                'model_confidence': model_confidence,
                
                # BAYESIAN ANALYSIS RESULTS
                'bayesian_confidence': bayesian_results['bayesian_confidence'],
                'bayesian_lower_bound': bayesian_results['bayesian_price_lower'],
                'bayesian_upper_bound': bayesian_results['bayesian_price_upper'],
                'credible_interval_lower': bayesian_results['credible_interval_lower'],
                'credible_interval_upper': bayesian_results['credible_interval_upper'],
                'prior_accuracy': bayesian_results['prior_accuracy'],
                'likelihood_score': bayesian_results['likelihood_score'],
                
                'indicators': indicators,
                'horizon_days': horizon_days
            }
            
            app_logger.info(
                f"Generated prediction for {symbol}: "
                f"{direction.value} from {current_price:.2f} to "
                f"{pred_summary['predicted_price']:.2f}"
            )
            
            return prediction
            
        except Exception as e:
            app_logger.error(f"Error generating prediction for {symbol}: {e}")
            return None
    
    def evaluate_model_accuracy(self, model: Prophet, df: pd.DataFrame) -> float:
        """
        Evaluate model accuracy using cross-validation
        
        Args:
            model: Trained Prophet model
            df: Historical data
        
        Returns:
            Accuracy score (0-1)
        """
        try:
            if len(df) < 30:
                return 0.5
            
            train_size = int(len(df) * 0.8)
            train_df = df[:train_size]
            val_df = df[train_size:]
            
            val_model = Prophet(
                daily_seasonality=True,
                weekly_seasonality=True,
                yearly_seasonality=True
            )
            val_model.fit(train_df[['ds', 'y']])
            
            val_forecast = val_model.predict(val_df[['ds']])
            
            actual = val_df['y'].values
            predicted = val_forecast['yhat'].values
            
            mape = np.mean(np.abs((actual - predicted) / actual)) * 100
            confidence = max(0, 1 - (mape / 20))
            
            return confidence
            
        except Exception as e:
            app_logger.warning(f"Could not evaluate model accuracy: {e}")
            return 0.5
    
    async def save_prediction(self, prediction_data: Dict) -> Optional[str]:
        """
        Save prediction to MongoDB
        
        Args:
            prediction_data: Prediction dictionary
        
        Returns:
            Prediction ID or None if failed
        """
        try:
            prediction = Prediction(
                symbol=prediction_data['symbol'],
                market=prediction_data.get('market', 'us'),
                prediction_date=prediction_data['prediction_date'],
                target_date=prediction_data['target_date'],
                predicted_price=prediction_data['predicted_price'],
                price_lower_bound=prediction_data['lower_bound'],
                price_upper_bound=prediction_data['upper_bound'],
                predicted_direction=prediction_data['direction'],
                direction_confidence=prediction_data['direction_confidence'],
                volatility=prediction_data['indicators'].get('volatility'),
                momentum_score=prediction_data['indicators'].get('momentum_score'),
                rsi=prediction_data['indicators'].get('rsi'),
                moving_avg_20=prediction_data['indicators'].get('moving_avg_20'),
                moving_avg_50=prediction_data['indicators'].get('moving_avg_50'),
                model_confidence=prediction_data['model_confidence']
            )
            
            await prediction.insert()
            
            app_logger.info(f"Saved prediction for {prediction.symbol} with ID {prediction.id}")
            return str(prediction.id)
            
        except Exception as e:
            app_logger.error(f"Error saving prediction: {e}")
            return None


# Global prediction engine instance
prediction_engine = PredictionEngine()
