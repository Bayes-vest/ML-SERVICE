"""
One-time script to fetch initial historical data
Run this once to populate your database with stock data
"""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.services.data_fetcher import data_fetcher
from app.db.session import init_db, close_db


async def main():
    print("=" * 60)
    print("BayesVest - Initial Data Fetch")
    print("=" * 60)
    print("\n⚠️  This will take approximately 30 minutes")
    print("    Due to Alpha Vantage free tier rate limits:")
    print("    - 5 API calls per minute")
    print("    - 30 stocks to fetch\n")
    
    input("Press Enter to start fetching data...")
    
    try:
        # Initialize database connection
        print("\n📊 Connecting to MongoDB...")
        await init_db()
        print("✅ Connected to MongoDB\n")
        
        # Fetch all stock data
        print("🚀 Starting data fetch for all stocks...")
        print("-" * 60)
        
        success, failed = await data_fetcher.update_all_stocks()
        
        print("\n" + "=" * 60)
        print("📈 Data Fetch Complete!")
        print("=" * 60)
        print(f"✅ Successfully fetched: {success} stocks")
        print(f"❌ Failed: {failed} stocks")
        print("\n🎉 You can now make predictions!")
        print("   Run: python main.py")
        print("   Then visit: http://localhost:8000/docs")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Fetch interrupted by user")
        print("   Partial data has been saved to database")
        print("   You can run this script again to fetch remaining data")
        
    except Exception as e:
        print(f"\n❌ Error during data fetch: {e}")
        print("   Check your Alpha Vantage API key in .env file")
        
    finally:
        # Close database connection
        await close_db()
        print("\n👋 Database connection closed")


if __name__ == "__main__":
    asyncio.run(main())