"""
Alpha Vantage API client with rate limiting and caching
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional, List, Dict
import aiohttp


from app.core.config import settings
from app.core.logging import app_logger
from app.models.database import APILog
from app.utils.cache import cache


class RateLimiter:
    """Rate limiter for API calls"""
    
    def __init__(self, calls_per_minute: int, calls_per_day: int):
        self.calls_per_minute = calls_per_minute
        self.calls_per_day = calls_per_day
        self.minute_calls: List[datetime] = []
        self.day_calls: List[datetime] = []
        self.lock = asyncio.Lock()
    
    async def acquire(self):
        """Wait until rate limit allows next call"""
        async with self.lock:
            now = datetime.utcnow()
            
            # Clean old entries
            minute_ago = now - timedelta(minutes=1)
            day_ago = now - timedelta(days=1)
            
            self.minute_calls = [t for t in self.minute_calls if t > minute_ago]
            self.day_calls = [t for t in self.day_calls if t > day_ago]
            
            # Check limits
            if len(self.minute_calls) >= self.calls_per_minute:
                wait_time = 60 - (now - self.minute_calls[0]).seconds
                app_logger.warning(f"Rate limit (minute): waiting {wait_time}s")
                await asyncio.sleep(wait_time)
                return await self.acquire()
            
            if len(self.day_calls) >= self.calls_per_day:
                wait_time = 86400 - (now - self.day_calls[0]).seconds
                app_logger.error(f"Daily rate limit reached: waiting {wait_time}s")
                await asyncio.sleep(wait_time)
                return await self.acquire()
            
            # Record call
            self.minute_calls.append(now)
            self.day_calls.append(now)


class AlphaVantageClient:
    """Alpha Vantage API client"""
    
    def __init__(self):
        self.base_url = settings.ALPHA_VANTAGE_BASE_URL
        self.api_key = settings.ALPHA_VANTAGE_API_KEY
        self.rate_limiter = RateLimiter(
            settings.ALPHA_VANTAGE_CALLS_PER_MINUTE,
            settings.ALPHA_VANTAGE_CALLS_PER_DAY
        )
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Context manager entry"""
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if self.session:
            await self.session.close()
    
    async def _make_request(self, params: dict, symbol: str = None) -> dict:
        """Make API request with rate limiting and logging"""
        await self.rate_limiter.acquire()
        
        params["apikey"] = self.api_key
        start_time = datetime.utcnow()
        
        try:
            async with self.session.get(self.base_url, params=params) as response:
                response_time = (datetime.utcnow() - start_time).total_seconds() * 1000
                data = await response.json()
                
                # Log request
                log = APILog(
                    service="alpha_vantage",
                    endpoint=params.get("function", "unknown"),
                    symbol=symbol,
                    response_code=response.status,
                    response_time_ms=response_time
                )
                await log.insert()
                
                # Check for errors
                if "Error Message" in data:
                    raise Exception(data["Error Message"])
                
                if "Note" in data:
                    app_logger.warning(f"Alpha Vantage rate limit note: {data['Note']}")
                
                return data
                
        except Exception as e:
            app_logger.error(f"Alpha Vantage API error: {e}")
            
            # Log error
            log = APILog(
                service="alpha_vantage",
                endpoint=params.get("function", "unknown"),
                symbol=symbol,
                response_code=500,
                error_message=str(e)
            )
            await log.insert()
            
            raise
    
    async def get_daily_data(
        self,
        symbol: str,
        outputsize: str = "full"
    ) -> Dict[str, dict]:
        """
        Get daily time series data
        
        Args:
            symbol: Stock symbol
            outputsize: 'compact' (100 data points) or 'full' (20+ years)
        
        Returns:
            Dictionary of date -> OHLCV data
        """
        # Check cache first
        cache_key = f"daily_data:{symbol}:{outputsize}"
        cached = await cache.get(cache_key)
        if cached:
            app_logger.info(f"Cache hit for daily data: {symbol}")
            return cached
        
        app_logger.info(f"Fetching daily data for {symbol} from Alpha Vantage")
        
        params = {
            "function": "TIME_SERIES_DAILY_ADJUSTED",
            "symbol": symbol,
            "outputsize": outputsize
        }
        
        data = await self._make_request(params, symbol)
        
        if "Time Series (Daily)" in data:
            time_series = data["Time Series (Daily)"]
            
            # Cache for 1 hour (will be refreshed by daily batch job)
            await cache.set(cache_key, time_series, ttl=3600)
            
            return time_series
        
        raise Exception(f"No time series data for {symbol}")
    
    async def get_quote(self, symbol: str) -> dict:
        """
        Get latest quote/price for a symbol
        
        Args:
            symbol: Stock symbol
        
        Returns:
            Quote data dictionary
        """
        # Check cache first
        cache_key = f"quote:{symbol}"
        cached = await cache.get(cache_key)
        if cached:
            return cached
        
        app_logger.info(f"Fetching quote for {symbol} from Alpha Vantage")
        
        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol
        }
        
        data = await self._make_request(params, symbol)
        
        if "Global Quote" in data:
            quote = data["Global Quote"]
            
            # Cache for 5 minutes
            await cache.set(cache_key, quote, ttl=300)
            
            return quote
        
        raise Exception(f"No quote data for {symbol}")
    
    async def get_company_overview(self, symbol: str) -> dict:
        """
        Get company overview/fundamental data
        
        Args:
            symbol: Stock symbol
        
        Returns:
            Company overview data
        """
        cache_key = f"overview:{symbol}"
        cached = await cache.get(cache_key)
        if cached:
            return cached
        
        app_logger.info(f"Fetching overview for {symbol} from Alpha Vantage")
        
        params = {
            "function": "OVERVIEW",
            "symbol": symbol
        }
        
        data = await self._make_request(params, symbol)
        
        # Cache for 24 hours (fundamental data changes slowly)
        await cache.set(cache_key, data, ttl=86400)
        
        return data


# Global client instance
alpha_vantage = AlphaVantageClient()
