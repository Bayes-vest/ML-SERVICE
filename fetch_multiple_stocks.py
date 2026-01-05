"""Fetch multiple stocks and test predictions across all of them"""
import asyncio
import aiohttp
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

from app.db.session import init_db, close_db
from app.models.database import StockData, MarketEnum

# Popular stocks for testing
STOCKS_TO_FETCH = ["MSFT", "GOOGL", "AMZN", "META", "NVDA"]

async def fetch_stock(session, symbol, api_key):
    """Fetch one stock from Alpha Vantage"""
    url = "https://www.alphavantage.co/query"
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "outputsize": "compact",
        "apikey": api_key
    }
    
    async with session.get(url, params=params) as response:
        return await response.json()

async def store_stock_data(symbol, data):
    """Store stock data in MongoDB"""
    if "Time Series (Daily)" not in data:
        print(f"   ❌ {symbol}: {data.get('Note', data.get('Error Message', 'Unknown error'))[:50]}")
        return False
    
    # Clear existing data
    await StockData.find(StockData.symbol == symbol).delete()
    
    time_series = data["Time Series (Daily)"]
    inserted = 0
    
    for date_str, values in time_series.items():
        try:
            stock_data = StockData(
                symbol=symbol,
                market=MarketEnum.US,
                date=datetime.strptime(date_str, '%Y-%m-%d'),
                open=float(values.get('1. open', 0)),
                high=float(values.get('2. high', 0)),
                low=float(values.get('3. low', 0)),
                close=float(values.get('4. close', 0)),
                volume=float(values.get('5. volume', 0)),
                adjusted_close=float(values.get('4. close', 0))
            )
            await stock_data.insert()
            inserted += 1
        except Exception as e:
            pass
    
    print(f"   ✅ {symbol}: {inserted} records")
    return True

async def main():
    print("=" * 50)
    print("  FETCHING MULTIPLE STOCKS FOR TESTING")
    print("  (Rate limit: 5 calls/min, please wait...)")
    print("=" * 50)
    
    await init_db()
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
    
    async with aiohttp.ClientSession() as session:
        for i, symbol in enumerate(STOCKS_TO_FETCH):
            print(f"\n📡 Fetching {symbol}...")
            data = await fetch_stock(session, symbol, api_key)
            await store_stock_data(symbol, data)
            
            # Rate limit: wait 15 seconds between calls
            if i < len(STOCKS_TO_FETCH) - 1:
                print("   ⏳ Waiting 15s for rate limit...")
                await asyncio.sleep(15)
    
    # Check total data
    print("\n" + "=" * 50)
    print("  DATA SUMMARY")
    print("=" * 50)
    
    for symbol in ["AAPL"] + STOCKS_TO_FETCH:
        count = await StockData.find(StockData.symbol == symbol).count()
        if count > 0:
            latest = await StockData.find_one(StockData.symbol == symbol, sort=[("date", -1)])
            print(f"{symbol}: {count} records, latest ${latest.close:.2f}")
        else:
            print(f"{symbol}: No data")
    
    await close_db()
    print("\n🎉 Done! Now run the prediction test.")

if __name__ == "__main__":
    asyncio.run(main())
