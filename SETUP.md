# BayesVest ML Service - Quick Setup Guide

## 🚀 Quick Start (Development)

### Step 1: Install Dependencies

```bash
# Navigate to ml-service directory
cd ml-service

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Setup MongoDB

**Option A: MongoDB Atlas (Recommended - Free & Easy)**
```bash
# 1. Sign up at https://www.mongodb.com/cloud/atlas/register
# 2. Create free cluster (M0 tier)
# 3. Get connection string
# 4. Add to .env file
```

**Option B: Local MongoDB**
```bash
# Ubuntu/Debian:
sudo apt-get install -y mongodb-org
sudo systemctl start mongod

# macOS (with Homebrew):
brew install mongodb-community@7.0
brew services start mongodb-community@7.0

# Windows: Download from https://www.mongodb.com/try/download/community
```

**Option C: Docker**
```bash
docker run -d --name bayesvest-mongo -p 27017:27017 mongo:7.0
```

**See MONGODB_SETUP.md for detailed instructions!**

### Step 3: Setup Redis

```bash
# Install Redis
# Ubuntu/Debian:
sudo apt-get install redis-server
sudo systemctl start redis

# macOS (with Homebrew):
brew install redis
brew services start redis

# Windows: Download from https://github.com/microsoftarchive/redis/releases

# Test Redis
redis-cli ping
# Should return: PONG
```

### Step 4: Get Alpha Vantage API Key

1. Go to https://www.alphavantage.co/support/#api-key
2. Sign up for a free API key
3. Copy your API key

### Step 5: Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Edit .env file with your configuration
nano .env  # or use your preferred editor
```

**Minimum required changes in .env:**
```bash
ALPHA_VANTAGE_API_KEY=YOUR_API_KEY_HERE
DATABASE_URL=mongodb://localhost:27017
DATABASE_NAME=bayesvest
REDIS_HOST=localhost
```

**For MongoDB Atlas (cloud):**
```bash
DATABASE_URL=mongodb+srv://username:password@cluster.xxxxx.mongodb.net/?retryWrites=true&w=majority
DATABASE_NAME=bayesvest
```

### Step 6: Run the Service

```bash
# Start the service
python main.py

# Or with uvicorn directly:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Step 7: Verify Installation

```bash
# Check health
curl http://localhost:8000/health

# View API docs
# Open browser: http://localhost:8000/docs
```

## 📊 Initial Data Load

After starting the service, you need to populate the database with historical stock data:

```bash
# Option 1: Run the data fetch script manually
python -c "
import asyncio
from app.services.data_fetcher import data_fetcher
asyncio.run(data_fetcher.update_all_stocks())
"

# Option 2: Wait for the scheduled job to run (01:00 daily)
# Option 3: Use the API to trigger data fetch (implement endpoint)
```

**Note:** Initial data fetch will take ~30 minutes due to API rate limits (5 calls/minute).

## 🧪 Testing the API

### Get prediction for a stock:
```bash
curl -X POST "http://localhost:8000/predictions/predict" \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "AAPL",
    "risk_profile": "moderate",
    "investment_horizon_days": 30
  }'
```

### List available stocks:
```bash
curl "http://localhost:8000/predictions/stocks?market=all"
```

### Batch predictions:
```bash
curl -X POST "http://localhost:8000/predictions/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "symbols": ["AAPL", "MSFT"],
    "risk_profile": "aggressive"
  }'
```

## 🔧 Troubleshooting

### Database connection error
```bash
# Check if MongoDB is running
sudo systemctl status mongod  # Linux
brew services list  # macOS

# Check database exists (auto-created by Beanie)
mongosh
use bayesvest
db.stats()
```

### Redis connection error
```bash
# Check if Redis is running
redis-cli ping

# Check Redis configuration
redis-cli CONFIG GET bind
```

### Alpha Vantage rate limit
```bash
# The service handles this automatically
# Check logs for rate limit messages
tail -f logs/bayesvest.log
```

### Import errors
```bash
# Make sure virtual environment is activated
which python  # Should point to venv/bin/python

# Reinstall dependencies
pip install --upgrade -r requirements.txt
```

## 📝 Development Workflow

### Making Changes

1. **Modify code**
   ```bash
   # Service auto-reloads if using --reload flag
   ```

2. **View logs**
   ```bash
   tail -f logs/bayesvest.log
   ```

3. **Test changes**
   ```bash
   pytest
   ```

4. **Clear cache if needed**
   ```bash
   curl -X DELETE "http://localhost:8000/predictions/cache/clear"
   ```

### Adding New Stocks

Edit `.env` file:
```bash
NIGERIAN_STOCKS=DANGCEM,MTNN,YOUR_NEW_STOCK
US_STOCKS=AAPL,MSFT,YOUR_NEW_STOCK
```

Restart service and fetch data for new stocks.

## 🚀 Production Deployment

### Using Docker (Recommended)

Create `Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

Create `docker-compose.yml`:
```yaml
version: '3.8'

services:
  ml-service:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:password@db:5432/bayesvest
      - REDIS_HOST=redis
    depends_on:
      - db
      - redis

  db:
    image: postgres:14
    environment:
      POSTGRES_DB: bayesvest
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

Run:
```bash
docker-compose up -d
```

### Environment Variables for Production

```bash
API_DEBUG=False
API_WORKERS=4
LOG_LEVEL=INFO
ENVIRONMENT=production
```

## 📚 Next Steps

1. **Integrate with Node.js backend**
   - Call ML service endpoints from your Express server
   - Add authentication middleware
   - Implement user-specific caching

2. **Add monitoring**
   - Set up Sentry for error tracking
   - Add Prometheus metrics
   - Configure alerts for failed batch jobs

3. **Optimize performance**
   - Tune database indexes
   - Adjust cache TTLs
   - Optimize batch job timing

4. **Add features**
   - Portfolio optimization
   - Backtesting endpoints
   - Historical performance tracking
   - Real-time WebSocket updates

## 🆘 Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| "ModuleNotFoundError" | Activate virtual environment |
| "Connection refused" | Check if PostgreSQL/Redis are running |
| "API rate limit" | Wait or adjust batch job timing |
| "Insufficient data" | Run initial data fetch |
| "Cache miss" | Normal on first request, will cache |

## 💡 Tips

- **Development**: Use `API_DEBUG=True` for detailed logs
- **Testing**: Use smaller stock universe to save API calls
- **Performance**: Keep cache warm with scheduled batch jobs
- **Monitoring**: Check `/health` endpoint regularly

---

Need help? Check the full README.md or raise an issue!
