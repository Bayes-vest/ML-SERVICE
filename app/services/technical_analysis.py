"""
Technical indicators and statistical analysis
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from datetime import datetime, timedelta

from app.core.logging import app_logger


class TechnicalAnalysis:
    """Technical analysis indicators calculator"""
    
    @staticmethod
    def calculate_rsi(prices: pd.Series, period: int = 14) -> float:
        """
        Calculate Relative Strength Index
        
        Args:
            prices: Series of closing prices
            period: RSI period (default 14)
        
        Returns:
            RSI value (0-100)
        """
        if len(prices) < period + 1:
            return 50.0  # Neutral if not enough data
        
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        return float(rsi.iloc[-1])
    
    @staticmethod
    def calculate_moving_average(prices: pd.Series, period: int) -> float:
        """
        Calculate Simple Moving Average
        
        Args:
            prices: Series of closing prices
            period: MA period
        
        Returns:
            Moving average value
        """
        if len(prices) < period:
            return float(prices.mean())
        
        ma = prices.rolling(window=period).mean()
        return float(ma.iloc[-1])
    
    @staticmethod
    def calculate_volatility(prices: pd.Series, period: int = 30) -> float:
        """
        Calculate historical volatility (annualized)
        
        Args:
            prices: Series of closing prices
            period: Period for calculation
        
        Returns:
            Annualized volatility
        """
        if len(prices) < 2:
            return 0.0
        
        returns = prices.pct_change().dropna()
        
        if len(returns) < period:
            volatility = returns.std()
        else:
            volatility = returns.tail(period).std()
        
        # Annualize (assuming 252 trading days)
        annualized_vol = volatility * np.sqrt(252)
        
        return float(annualized_vol)
    
    @staticmethod
    def calculate_momentum(prices: pd.Series, period: int = 20) -> float:
        """
        Calculate momentum score
        
        Args:
            prices: Series of closing prices
            period: Period for momentum calculation
        
        Returns:
            Momentum score (-1 to 1)
        """
        if len(prices) < period + 1:
            return 0.0
        
        current_price = prices.iloc[-1]
        past_price = prices.iloc[-period]
        
        momentum = (current_price - past_price) / past_price
        
        # Normalize to -1 to 1 range (cap at +/-50% change)
        normalized = np.clip(momentum / 0.5, -1, 1)
        
        return float(normalized)
    
    @staticmethod
    def calculate_bollinger_bands(
        prices: pd.Series,
        period: int = 20,
        std_dev: float = 2.0
    ) -> Tuple[float, float, float]:
        """
        Calculate Bollinger Bands
        
        Args:
            prices: Series of closing prices
            period: Period for moving average
            std_dev: Number of standard deviations
        
        Returns:
            Tuple of (middle_band, upper_band, lower_band)
        """
        if len(prices) < period:
            return (float(prices.mean()), float(prices.mean()), float(prices.mean()))
        
        middle = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        
        return (
            float(middle.iloc[-1]),
            float(upper.iloc[-1]),
            float(lower.iloc[-1])
        )
    
    @staticmethod
    def calculate_macd(
        prices: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9
    ) -> Dict[str, float]:
        """
        Calculate MACD (Moving Average Convergence Divergence)
        
        Args:
            prices: Series of closing prices
            fast: Fast EMA period
            slow: Slow EMA period
            signal: Signal line period
        
        Returns:
            Dictionary with MACD, signal, and histogram
        """
        if len(prices) < slow:
            return {"macd": 0.0, "signal": 0.0, "histogram": 0.0}
        
        ema_fast = prices.ewm(span=fast, adjust=False).mean()
        ema_slow = prices.ewm(span=slow, adjust=False).mean()
        
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        
        return {
            "macd": float(macd_line.iloc[-1]),
            "signal": float(signal_line.iloc[-1]),
            "histogram": float(histogram.iloc[-1])
        }
    
    @staticmethod
    def calculate_support_resistance(
        prices: pd.Series,
        period: int = 20
    ) -> Dict[str, float]:
        """
        Calculate support and resistance levels
        
        Args:
            prices: Series of closing prices
            period: Lookback period
        
        Returns:
            Dictionary with support and resistance levels
        """
        if len(prices) < period:
            recent_prices = prices
        else:
            recent_prices = prices.tail(period)
        
        resistance = float(recent_prices.max())
        support = float(recent_prices.min())
        current = float(prices.iloc[-1])
        
        # Calculate distance from support/resistance
        distance_to_resistance = (resistance - current) / current
        distance_to_support = (current - support) / current
        
        return {
            "resistance": resistance,
            "support": support,
            "distance_to_resistance": distance_to_resistance,
            "distance_to_support": distance_to_support
        }
    
    @staticmethod
    def calculate_all_indicators(df: pd.DataFrame) -> Dict[str, any]:
        """
        Calculate all technical indicators
        
        Args:
            df: DataFrame with OHLCV data
        
        Returns:
            Dictionary of all indicators
        """
        prices = df['close']
        
        try:
            indicators = {
                "rsi": TechnicalAnalysis.calculate_rsi(prices),
                "moving_avg_20": TechnicalAnalysis.calculate_moving_average(prices, 20),
                "moving_avg_50": TechnicalAnalysis.calculate_moving_average(prices, 50),
                "volatility": TechnicalAnalysis.calculate_volatility(prices),
                "momentum_score": TechnicalAnalysis.calculate_momentum(prices),
            }
            
            # Bollinger Bands
            bb_middle, bb_upper, bb_lower = TechnicalAnalysis.calculate_bollinger_bands(prices)
            indicators["bollinger_middle"] = bb_middle
            indicators["bollinger_upper"] = bb_upper
            indicators["bollinger_lower"] = bb_lower
            
            # MACD
            macd_data = TechnicalAnalysis.calculate_macd(prices)
            indicators.update({
                f"macd_{k}": v for k, v in macd_data.items()
            })
            
            # Support/Resistance
            sr_data = TechnicalAnalysis.calculate_support_resistance(prices)
            indicators.update(sr_data)
            
            return indicators
            
        except Exception as e:
            app_logger.error(f"Error calculating indicators: {e}")
            return {}
    
    @staticmethod
    def get_trend_signal(indicators: Dict[str, float]) -> str:
        """
        Determine overall trend signal from indicators
        
        Args:
            indicators: Dictionary of technical indicators
        
        Returns:
            Trend signal: 'bullish', 'bearish', or 'neutral'
        """
        signals = []
        
        # RSI signal
        rsi = indicators.get("rsi", 50)
        if rsi > 70:
            signals.append(-1)  # Overbought
        elif rsi < 30:
            signals.append(1)  # Oversold
        else:
            signals.append(0)
        
        # Moving average crossover
        ma_20 = indicators.get("moving_avg_20", 0)
        ma_50 = indicators.get("moving_avg_50", 0)
        if ma_20 > ma_50:
            signals.append(1)  # Bullish
        elif ma_20 < ma_50:
            signals.append(-1)  # Bearish
        else:
            signals.append(0)
        
        # Momentum
        momentum = indicators.get("momentum_score", 0)
        if momentum > 0.3:
            signals.append(1)
        elif momentum < -0.3:
            signals.append(-1)
        else:
            signals.append(0)
        
        # MACD
        macd_hist = indicators.get("macd_histogram", 0)
        if macd_hist > 0:
            signals.append(1)
        elif macd_hist < 0:
            signals.append(-1)
        else:
            signals.append(0)
        
        # Average signal
        avg_signal = sum(signals) / len(signals)
        
        if avg_signal > 0.3:
            return "bullish"
        elif avg_signal < -0.3:
            return "bearish"
        else:
            return "neutral"
