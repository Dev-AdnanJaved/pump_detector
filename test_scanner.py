"""
TEST SCANNER - Dry run without Telegram
Test the scanner logic without sending alerts
"""

import asyncio
import aiohttp
from binance_pump_scanner_bot import BinanceFuturesAPI, TechnicalAnalyzer


async def test_scanner():
    """Test scanner on live data"""
    
    print("="*60)
    print("TESTING PUMP SCANNER")
    print("="*60)
    
    session = aiohttp.ClientSession()
    binance = BinanceFuturesAPI(session)
    analyzer = TechnicalAnalyzer()
    
    try:
        # Get top symbols
        print("\n1. Fetching top volume symbols...")
        symbols = await binance.get_top_volume_symbols(20)
        print(f"   Found {len(symbols)} symbols: {', '.join(symbols[:5])}...")
        
        # Test on first 3 symbols
        print("\n2. Testing analysis on 3 symbols...")
        
        for symbol in symbols[:3]:
            print(f"\n{'='*60}")
            print(f"Analyzing {symbol}")
            print(f"{'='*60}")
            
            # Fetch 1h data
            df = await binance.get_klines(symbol, '1h', 500)
            
            if df is None:
                print(f"   ❌ No data available")
                continue
            
            # Analyze
            analysis = analyzer.analyze_timeframe(df)
            
            if 'error' in analysis:
                print(f"   ❌ {analysis['error']}")
                continue
            
            # Print results
            print(f"\n📊 ANALYSIS RESULTS:")
            print(f"   Score: {analysis['score']}/100")
            print(f"   Price: ${analysis['price']:.8f}")
            print(f"   EMA Aligned: {'✅' if analysis['ema_aligned'] else '❌'}")
            print(f"   Price vs EMA9: {analysis['price_above_ema9_pct']:+.2f}%")
            print(f"   Volume Ratio: {analysis['avg_vol_ratio']:.2f}x")
            print(f"   Max Spike: {analysis['max_vol_spike']:.2f}x")
            print(f"   Volume Trend: {analysis['vol_trend_pct']:+.1f}%")
            print(f"   RSI: {analysis['rsi']:.1f}")
            
            # Determine signal
            if analysis['score'] >= 60:
                print(f"\n   🚀 STRONG SIGNAL DETECTED!")
            elif analysis['score'] >= 40:
                print(f"\n   ⚠️ MODERATE SIGNAL")
            elif analysis['score'] >= 30:
                print(f"\n   📊 WEAK SIGNAL")
            else:
                print(f"\n   ❌ NO SIGNAL")
        
        print(f"\n{'='*60}")
        print("TEST COMPLETE")
        print(f"{'='*60}\n")
        
    finally:
        await session.close()


if __name__ == "__main__":
    print("\n🔍 Running scanner test (no Telegram alerts)\n")
    asyncio.run(test_scanner())
