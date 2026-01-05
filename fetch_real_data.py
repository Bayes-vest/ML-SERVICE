"""Fetch real AAPL data and store in MongoDB - fixed version"""
import asyncio
import aiohttp
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

# Now import app modules after loading env
from app.db.session import init_db, close_db
from app.models.database import StockData, MarketEnum

async def fetch_and_store():
    print("🚀 Fetching real AAPL data from Alpha Vantage...\n")
    
    # Initialize database
    await init_db()
    
    # Get API key
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
    url = "https://www.alphavantage.co/query"
    
    params = {
        "function": "TIME_SERIES_DAILY",  # Use non-adjusted (free tier)
        "symbol": "AAPL",
        "outputsize": "compact",  # 100 data points (free tier)
        "apikey": api_key
    }

    
    print("📡 Calling Alpha Vantage API...")
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            data = await response.json()
    
    if "Time Series (Daily)" not in data:
        print(f"❌ Error: {data}")
        return
    
    time_series = data["Time Series (Daily)"]
    print(f"✅ Got {len(time_series)} data points from API")
    
    # Clear existing AAPL data
    deleted = await StockData.find(StockData.symbol == "AAPL").delete()
    print(f"🗑️  Cleared existing AAPL data")
    
    # Insert new data
    print("💾 Inserting data into MongoDB...")
    inserted = 0
    for date_str, values in time_series.items():
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
            
            stock_data = StockData(
                symbol="AAPL",
                market=MarketEnum.US,
                date=date_obj,
                open=float(values.get('1. open', 0)),
                high=float(values.get('2. high', 0)),
                low=float(values.get('3. low', 0)),
                close=float(values.get('4. close', 0)),
                volume=float(values.get('6. volume', 0)),
                adjusted_close=float(values.get('5. adjusted close', 0))
            )
            await stock_data.insert()
            inserted += 1
            
            if inserted % 500 == 0:
                print(f"   Inserted {inserted} records...")
                
        except Exception as e:
            print(f"   Error inserting {date_str}: {e}")
    
    print(f"\n✅ Successfully inserted {inserted} records!")
    
    # Verify
    count = await StockData.find(StockData.symbol == "AAPL").count()
    latest = await StockData.find_one(StockData.symbol == "AAPL", sort=[("date", -1)])
    
    print(f"📊 Database now has {count} AAPL records")
    if latest:
        print(f"📈 Latest: {latest.date.strftime('%Y-%m-%d')} - Close: ${latest.close:.2f}")
    
    await close_db()
    print("\n🎉 Done! You can now test predictions with real data.")

if __name__ == "__main__":
    asyncio.run(fetch_and_store())
