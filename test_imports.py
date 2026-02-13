#!/usr/bin/env python3
"""
Quick test script for unified API
"""
import sys
sys.path.insert(0, '/home/indra/Desktop/bloom/be')

print("Testing imports...")
try:
    from backend.api.main_unified import app
    print("✅ App imported successfully")
    
    # Check if nepse_scraper is available
    import backend.api.main_unified as main_module
    if main_module.NEPSE_SCRAPER_AVAILABLE:
        print("✅ nepse_scraper is available")
    else:
        print("❌ nepse_scraper is NOT available")
    
    print("\n✅ All imports successful! Server can start.")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()