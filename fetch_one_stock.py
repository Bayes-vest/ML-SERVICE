"""Fetch just one stock for quick testing"""
import asyncio
from app.services.data_fetcher import data_fetcher
from app.db.session import init_db, close_db
from app.models.database import StockData, MarketEnum

async def main():
    print("🚀 Fetching real AAPL data from Alpha Vantage...")
    print("   This will take about 1-2 minutes\n")
    
    await init_db()
    
    # Clear existing sample data
    deleted = await StockData.find(StockData.symbol == "AAPL").delete()
    print(f"🗑️  Cleared {deleted.deleted_count if deleted else 0} sample records")
    
    # Fetch real data
    success = await data_fetcher.fetch_stock_data("AAPL", MarketEnum.US)
    
    if success:
        count = await StockData.find(StockData.symbol == "AAPL").count()
        sample = await StockData.find_one(StockData.symbol == "AAPL", sort=[("date", -1)])
        print(f"\n✅ Success! Loaded {count} real data points for AAPL")
        print(f"📈 Latest: {sample.date.strftime('%Y-%m-%d')} - Close: ${sample.close:.2f}")
    else:
        print("❌ Failed to fetch data. Check your Alpha Vantage API key.")
    
    await close_db()

if __name__ == "__main__":
    asyncio.run(main())
