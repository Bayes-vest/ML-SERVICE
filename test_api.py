"""Test Alpha Vantage API connection and debug"""
import asyncio
import aiohttp
from dotenv import load_dotenv
import os

load_dotenv()

async def test_api():
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")
    url = "https://www.alphavantage.co/query"
    
    print(f"API Key (first 8 chars): {api_key[:8]}...")
    print(f"Testing connection to Alpha Vantage...")
    
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": "AAPL",
        "outputsize": "compact",
        "apikey": api_key
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as response:
            print(f"Response status: {response.status}")
            data = await response.json()
            
            if "Error Message" in data:
                print(f"❌ API Error: {data['Error Message']}")
            elif "Note" in data:
                print(f"⚠️  Rate Limited: {data.get('Note', '')[:100]}")
            elif "Time Series (Daily)" in data:
                ts = data["Time Series (Daily)"]
                dates = list(ts.keys())[:5]
                print(f"✅ Success! Got {len(ts)} data points")
                print(f"Latest dates: {dates}")
                latest = ts[dates[0]]
                print(f"Latest close: ${latest['4. close']}")
            else:
                print(f"Unknown response: {list(data.keys())}")

if __name__ == "__main__":
    asyncio.run(test_api())
