#!/usr/bin/env python3
"""
NEPSE Real-time Data API Server
FastAPI backend with WebSocket support for live dashboard
"""
import sys
sys.path.insert(0, '/home/indra/Desktop/bloom/venv/lib/python3.12/site-packages')

import asyncio
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
import warnings

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from nepse_scraper import NepseScraper
import uvicorn

# Suppress SSL warnings (required for NEPSE)
warnings.filterwarnings('ignore', message='Unverified HTTPS request')
warnings.filterwarnings('ignore', category=Warning)

app = FastAPI(
    title="NEPSE Real-time API",
    description="Real-time Nepal Stock Exchange data API with WebSocket support",
    version="1.0.0"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize scraper
scraper = NepseScraper(verify_ssl=False)

# Cache for storing latest data
cache = {
    "today_prices": [],
    "market_summary": {},
    "last_update": None,
    "top_gainers": [],
    "top_losers": []
}

class ConnectionManager:
    """Manage WebSocket connections"""
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"🔌 New client connected. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        print(f"🔌 Client disconnected. Total: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Send message to all connected clients"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        
        # Clean up disconnected clients
        for conn in disconnected:
            if conn in self.active_connections:
                self.active_connections.remove(conn)

manager = ConnectionManager()

def calculate_change(stock: dict) -> dict:
    """Calculate price change for a stock"""
    try:
        close = float(stock.get('closePrice', 0) or stock.get('lastUpdatedPrice', 0))
        prev = float(stock.get('previousDayClosePrice', 0) or close)
        
        if prev > 0:
            change = close - prev
            change_pct = (change / prev) * 100
        else:
            change = 0
            change_pct = 0
        
        return {
            **stock,
            "change": round(change, 2),
            "changePercent": round(change_pct, 2),
            "isUp": change >= 0
        }
    except Exception:
        return {**stock, "change": 0, "changePercent": 0, "isUp": True}

@app.get("/")
async def root():
    """API info endpoint"""
    return {
        "name": "NEPSE Real-time API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "market_status": "/api/market-status",
            "today_prices": "/api/today-prices",
            "stock_detail": "/api/stock/{symbol}",
            "top_gainers": "/api/top-gainers",
            "top_losers": "/api/top-losers",
            "market_summary": "/api/market-summary",
            "websocket": "/ws"
        }
    }

@app.get("/api/market-status")
async def market_status():
    """Check if NEPSE market is open"""
    try:
        is_open = scraper.is_market_open()
        return {
            "isOpen": is_open,
            "tradingHours": "Sunday - Thursday, 11:00 AM - 3:00 PM NPT",
            "lastChecked": datetime.now().isoformat()
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e), "isOpen": False}
        )

@app.get("/api/today-prices")
async def today_prices():
    """Get today's prices for all stocks"""
    try:
        prices = scraper.get_today_price()
        # Enrich with calculated fields
        enriched = [calculate_change(stock) for stock in prices]
        
        # Update cache
        cache["today_prices"] = enriched
        cache["last_update"] = datetime.now().isoformat()
        
        return {
            "count": len(enriched),
            "data": enriched,
            "timestamp": cache["last_update"]
        }
    except Exception as e:
        # Return cached data if available
        if cache["today_prices"]:
            return {
                "count": len(cache["today_prices"]),
                "data": cache["today_prices"],
                "timestamp": cache["last_update"],
                "cached": True,
                "error": str(e)
            }
        return JSONResponse(
            status_code=500,
            content={"error": str(e), "count": 0, "data": []}
        )

@app.get("/api/stock/{symbol}")
async def stock_detail(symbol: str):
    """Get detailed info for a specific stock"""
    try:
        info = scraper.get_ticker_info(symbol.upper())
        return info
    except Exception as e:
        return JSONResponse(
            status_code=404,
            content={"error": f"Stock {symbol} not found", "details": str(e)}
        )

@app.get("/api/top-gainers")
async def top_gainers(limit: int = 10):
    """Get top gaining stocks"""
    try:
        if not cache["today_prices"]:
            await today_prices()
        
        # Sort by change percentage
        sorted_stocks = sorted(
            cache["today_prices"],
            key=lambda x: x.get("changePercent", 0),
            reverse=True
        )
        
        return {
            "count": min(limit, len(sorted_stocks)),
            "data": sorted_stocks[:limit],
            "timestamp": cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )

@app.get("/api/top-losers")
async def top_losers(limit: int = 10):
    """Get top losing stocks"""
    try:
        if not cache["today_prices"]:
            await today_prices()
        
        # Sort by change percentage (ascending)
        sorted_stocks = sorted(
            cache["today_prices"],
            key=lambda x: x.get("changePercent", 0)
        )
        
        return {
            "count": min(limit, len(sorted_stocks)),
            "data": sorted_stocks[:limit],
            "timestamp": cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )

@app.get("/api/market-summary")
async def market_summary():
    """Get overall market summary"""
    try:
        if not cache["today_prices"]:
            await today_prices()
        
        prices = cache["today_prices"]
        
        if not prices:
            return {"error": "No data available"}
        
        # Calculate totals
        total_volume = sum(float(s.get('totalTradedQuantity', 0) or 0) for s in prices)
        total_value = sum(float(s.get('totalTradedValue', 0) or 0) for s in prices)
        total_trades = sum(int(s.get('totalTrades', 0) or 0) for s in prices)
        
        # Count gainers vs losers
        gainers = sum(1 for s in prices if s.get("changePercent", 0) > 0)
        losers = sum(1 for s in prices if s.get("changePercent", 0) < 0)
        unchanged = len(prices) - gainers - losers
        
        return {
            "totalStocks": len(prices),
            "gainers": gainers,
            "losers": losers,
            "unchanged": unchanged,
            "totalVolume": int(total_volume),
            "totalValue": round(total_value, 2),
            "totalTrades": total_trades,
            "timestamp": cache["last_update"]
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": str(e)}
        )

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await manager.connect(websocket)
    
    try:
        # Send initial data
        if cache["today_prices"]:
            await websocket.send_json({
                "type": "initial",
                "data": cache["today_prices"][:20],  # Send top 20
                "timestamp": cache["last_update"]
            })
        
        # Keep connection alive and listen for client messages
        while True:
            try:
                # Wait for message from client
                message = await websocket.receive_text()
                data = json.loads(message)
                
                action = data.get("action")
                
                if action == "subscribe":
                    symbol = data.get("symbol")
                    if symbol:
                        # Send specific stock data
                        stock_data = next(
                            (s for s in cache["today_prices"] if s.get("symbol") == symbol.upper()),
                            None
                        )
                        if stock_data:
                            await websocket.send_json({
                                "type": "stock_update",
                                "symbol": symbol,
                                "data": stock_data
                            })
                
                elif action == "ping":
                    await websocket.send_json({"type": "pong"})
                    
            except asyncio.TimeoutError:
                # Send heartbeat
                await websocket.send_json({"type": "heartbeat"})
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)

async def broadcast_updates():
    """Background task to fetch and broadcast updates"""
    while True:
        try:
            # Fetch fresh data
            prices = scraper.get_today_price()
            enriched = [calculate_change(stock) for stock in prices]
            
            # Update cache
            cache["today_prices"] = enriched
            cache["last_update"] = datetime.now().isoformat()
            
            # Broadcast to all clients
            await manager.broadcast({
                "type": "market_update",
                "count": len(enriched),
                "timestamp": cache["last_update"],
                "top_movers": sorted(enriched, key=lambda x: abs(x.get("changePercent", 0)), reverse=True)[:10]
            })
            
            print(f"📊 Updated and broadcasted {len(enriched)} stocks at {cache['last_update']}")
            
        except Exception as e:
            print(f"❌ Error in broadcast loop: {e}")
        
        # Wait 30 seconds before next update
        await asyncio.sleep(30)

@app.on_event("startup")
async def startup_event():
    """Initialize data on startup"""
    print("🚀 Starting NEPSE Real-time API Server...")
    print("📊 Fetching initial market data...")
    
    try:
        # Pre-fetch data
        prices = scraper.get_today_price()
        cache["today_prices"] = [calculate_change(stock) for stock in prices]
        cache["last_update"] = datetime.now().isoformat()
        print(f"✅ Cached {len(prices)} stocks")
        
        # Start background broadcaster
        asyncio.create_task(broadcast_updates())
        print("✅ Background updater started")
        
    except Exception as e:
        print(f"⚠️  Error during startup: {e}")
    
    print("\n🌐 Server ready!")
    print("📖 API Documentation: http://localhost:8000/docs")
    print("🔌 WebSocket: ws://localhost:8000/ws")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
