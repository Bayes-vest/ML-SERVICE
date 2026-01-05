"""Quick script to insert sample AAPL data for testing"""
import asyncio
from datetime import datetime, timedelta
import random
from app.db.session import init_db
from app.models.database import StockData, MarketEnum

async def insert_sample_data():
    await init_db()
    
    print("Inserting sample AAPL data for testing...")
    
    # Generate 200 days of sample data
    base_price = 150.0
    today = datetime.utcnow()
    
    for i in range(200):
        date = today - timedelta(days=200-i)
        
        # Simulate random walk
        change = random.uniform(-3, 3.5)  # Slight upward bias
        base_price += change
        base_price = max(100, base_price)  # Floor at 100
        
        open_price = base_price + random.uniform(-2, 2)
        high_price = max(open_price, base_price) + random.uniform(0, 3)
        low_price = min(open_price, base_price) - random.uniform(0, 3)
        close_price = base_price
        volume = random.randint(50000000, 100000000)
        
        stock_data = StockData(
            symbol="AAPL",
            market=MarketEnum.US,
            date=date,
            open=open_price,
            high=high_price,
            low=low_price,
            close=close_price,
            volume=volume,
            adjusted_close=close_price
        )
        
        await stock_data.insert()
    
    count = await StockData.count()
    print(f"✅ Inserted sample data. Total records: {count}")
    print("You can now test predictions!")

if __name__ == "__main__":
    asyncio.run(insert_sample_data())
