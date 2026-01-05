"""Quick script to check database status"""
import asyncio
from app.db.session import init_db
from app.models.database import StockData

async def check():
    await init_db()
    count = await StockData.count()
    print(f"Stock data count: {count}")
    
    if count > 0:
        # Get sample
        sample = await StockData.find_one()
        print(f"Sample: {sample.symbol} - {sample.date}")
    else:
        print("No stock data found. Run fetch_initial_data.py first!")

if __name__ == "__main__":
    asyncio.run(check())
