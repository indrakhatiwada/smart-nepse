#!/bin/bash
# Start NEPSE Unified API with proper venv activation

cd /home/indra/Desktop/bloom/be

# Activate virtual environment
source venv/bin/activate

# Check if nepse_scraper is available
python3 -c "from nepse_scraper import NepseScraper; print('✅ nepse_scraper found')" 2>&1

# Start the unified API
echo "🚀 Starting NEPSE Unified Intelligence API..."
echo "📚 API Docs: http://localhost:8000/docs"
echo ""

python3 -m uvicorn backend.api.main_unified:app \
    --host 0.0.0.0 \
    --port 8000 \
    --reload \
    --log-level info