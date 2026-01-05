"""Test predictions across all stocks and find best investments"""
import asyncio
import aiohttp
from datetime import datetime

STOCKS = ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA"]
BUDGET = 20  # User's budget in dollars
RISK_PROFILE = "very_aggressive"  # User is willing to take risks

async def get_prediction(session, symbol):
    """Get prediction for a single stock"""
    url = "http://localhost:8000/predictions/predict"
    body = {
        "symbol": symbol,
        "risk_profile": RISK_PROFILE,
        "investment_horizon_days": 30
    }
    
    try:
        async with session.post(url, json=body) as response:
            if response.status == 200:
                return await response.json()
            else:
                return None
    except Exception as e:
        print(f"Error for {symbol}: {e}")
        return None

async def main():
    print("=" * 70)
    print("  BAYESVEST - INVESTMENT RECOMMENDATIONS FOR YOU")
    print("=" * 70)
    print(f"  👤 Profile: 18 years old, ${BUDGET} budget, willing to take risks")
    print(f"  🎯 Risk Profile: {RISK_PROFILE.upper()}")
    print("=" * 70)
    
    results = []
    
    async with aiohttp.ClientSession() as session:
        for symbol in STOCKS:
            print(f"\n📊 Analyzing {symbol}...")
            prediction = await get_prediction(session, symbol)
            
            if prediction:
                rec = prediction.get("recommendation", {})
                pred = prediction.get("prediction", {})
                price = prediction.get("current_price", {})
                beginner = rec.get("beginner_explanation", {})
                
                current_price = price.get("current_price", 0)
                predicted_price = pred.get("predicted_price", 0)
                expected_return = (predicted_price - current_price) / current_price if current_price else 0
                
                results.append({
                    "symbol": symbol,
                    "current_price": current_price,
                    "predicted_price": predicted_price,
                    "expected_return": expected_return,
                    "direction": pred.get("direction", "unknown"),
                    "action": rec.get("action", "hold"),
                    "confidence": rec.get("confidence", 0),
                    "bayesian_confidence": pred.get("bayesian_confidence", 0),
                    "position_size": rec.get("position_size", 0),
                    "emoji": beginner.get("emoji", "❓"),
                    "title": beginner.get("title", "Unknown"),
                    "simple": beginner.get("simple_explanation", ""),
                    "money_advice": beginner.get("money_advice", ""),
                    "next_steps": beginner.get("next_steps", [])
                })
            else:
                print(f"   ❌ Failed to get prediction")
    
    # Sort by expected return (best first)
    results.sort(key=lambda x: x["expected_return"], reverse=True)
    
    # Print results
    print("\n" + "=" * 70)
    print("  📈 PREDICTION RESULTS (Best to Worst)")
    print("=" * 70)
    
    for i, r in enumerate(results, 1):
        print(f"\n{i}. {r['emoji']} {r['symbol']} - {r['title']}")
        print(f"   Current: ${r['current_price']:.2f} → Predicted: ${r['predicted_price']:.2f}")
        print(f"   Expected Return: {r['expected_return']:.1%}")
        print(f"   Bayesian Confidence: {r['bayesian_confidence']:.1%}")
        print(f"   Action: {r['action'].upper()}")
        print(f"   {r['simple']}")
    
    # Best investment recommendation
    print("\n" + "=" * 70)
    print("  💰 MY RECOMMENDATION FOR YOUR $20")
    print("=" * 70)
    
    buy_candidates = [r for r in results if r["action"] in ["buy", "strong_buy"]]
    
    if buy_candidates:
        best = buy_candidates[0]
        suggested_investment = min(BUDGET * best["position_size"], BUDGET)
        print(f"\n✅ INVEST IN: {best['symbol']}")
        print(f"   {best['simple']}")
        print(f"   Expected Return: {best['expected_return']:.1%}")
        print(f"   Suggested Amount: ${suggested_investment:.2f} of your ${BUDGET}")
        print(f"\n   Next Steps:")
        for step in best.get("next_steps", [])[:3]:
            print(f"   {step}")
    else:
        print("\n⏳ WAIT - No good buys right now")
        print("   Our AI doesn't see any great opportunities at the moment.")
        print("   Keep your $20 safe and check back later!")
        
        # Show least bad option
        if results:
            least_bad = max(results, key=lambda x: x["expected_return"])
            print(f"\n   Closest to a buy: {least_bad['symbol']} ({least_bad['expected_return']:.1%})")
    
    print("\n" + "=" * 70)
    print("  ⚠️ DISCLAIMER")
    print("=" * 70)
    print("  🚨 This is NOT financial advice!")
    print("  🎓 This is an AI learning tool for educational purposes only.")
    print("  💸 Never invest money you can't afford to lose.")
    print("  📚 Always do your own research before investing.")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(main())
