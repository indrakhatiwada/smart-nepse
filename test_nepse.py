#!/usr/bin/env python3
"""Test NEPSE data fetching"""
import sys
sys.path.insert(0, '/home/indra/Desktop/bloom/venv/lib/python3.12/site-packages')

from nepse_scraper import NepseScraper
import json

print("🔌 Initializing NEPSE scraper...")
print("=" * 60)

try:
    # Initialize with SSL verification disabled (required for NEPSE)
    scraper = NepseScraper(verify_ssl=False)
    print("✅ Scraper initialized successfully\n")
    
    # Test 1: Check if market is open
    print("📊 Testing: Market Status")
    print("-" * 60)
    try:
        is_open = scraper.is_market_open()
        print(f"Market Open: {'✅ YES' if is_open else '❌ NO'}")
    except Exception as e:
        print(f"❌ Error checking market status: {e}")
    
    # Test 2: Get today's prices
    print("\n📈 Testing: Today's Prices")
    print("-" * 60)
    try:
        today_prices = scraper.get_today_price()
        print(f"✅ Fetched {len(today_prices)} stock records")
        
        # Show first 5 stocks
        print("\nFirst 5 stocks:")
        for i, stock in enumerate(today_prices[:5]):
            print(f"  {i+1}. {stock.get('symbol', 'N/A')}: Rs.{stock.get('closingPrice', stock.get('lastTradedPrice', 'N/A'))}")
        
        # Find NABIL
        nabil = next((s for s in today_prices if s.get('symbol') == 'NABIL'), None)
        if nabil:
            print(f"\n✅ Found NABIL:")
            print(json.dumps(nabil, indent=2))
        else:
            print("\n⚠️  NABIL not found in today's data")
            
    except Exception as e:
        print(f"❌ Error fetching today's prices: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 3: Get NABIL info
    print("\n🏦 Testing: NABIL Ticker Info")
    print("-" * 60)
    try:
        nabil_info = scraper.get_ticker_info('NABIL')
        print(f"✅ Fetched NABIL info:")
        print(f"  Company: {nabil_info.get('security', {}).get('securityName', 'N/A')}")
        print(f"  Symbol: {nabil_info.get('security', {}).get('symbol', 'N/A')}")
        print(f"  Sector: {nabil_info.get('security', {}).get('sectorName', 'N/A')}")
    except Exception as e:
        print(f"❌ Error fetching NABIL info: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)
    print("✅ All tests completed!")
    
except Exception as e:
    print(f"\n❌ Critical error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
