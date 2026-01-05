# BayesVest ML Service

Production-ready Machine Learning API for stock predictions and personalized investment recommendations.

## Features

### Core Capabilities
- **Stock Price Prediction**: Prophet-based time series forecasting for 30+ stocks
- **Technical Analysis**: RSI, Moving Averages, Volatility, Momentum, MACD, Bollinger Bands
- **Risk-Adjusted Recommendations**: Personalized buy/sell/hold advice based on user risk profile
- **Batch Processing**: Daily automated data updates and prediction generation
- **Caching**: Redis-based caching for fast responses
- **Rate Limiting**: Smart Alpha Vantage API management (free tier optimized)

### Markets Supported
- **Nigerian Stocks**: 15 blue-chip stocks (DANGCEM, MTNN, NESTLE, etc.)
- **US Stocks**: 15 major stocks (AAPL, MSFT, GOOGL, etc.)

### Risk Profiles
- **Conservative**: Low volatility, high confidence threshold
- **Moderate**: Balanced approach
- **Aggressive**: Higher volatility tolerance
- **Very Aggressive**: Maximum risk appetite

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    FastAPI Application                       │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │ Predictions  │  │   Health     │  │   Utilities     │   │
│  │   Endpoints  │  │   Endpoints  │  │                 │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
├─────────────────────────────────────────────────────────────┤
│                      Services Layer                          │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Prediction  │  │Recommendation│  │ Alpha Vantage   │   │
│  │   Engine     │  │   Engine     │  │    Client       │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────────┐   │
│  │  Technical   │  │Data Fetcher  │  │   Scheduler     │   │
│  │   Analysis   │  │   Service    │  │                 │   │
│  └──────────────┘  └──────────────┘  └─────────────────┘   │
├─────────────────────────────────────────────────────────────┤
│                       Data Layer                             │
│  ┌──────────────┐  ┌──────────────┐                         │
│  │  PostgreSQL  │  │    Redis     │                         │
│  │   Database   │  │    Cache     │                         │
│  └──────────────┘  └──────────────┘                         │
└─────────────────────────────────────────────────────────────┘
```

## Setup

### Prerequisites
- Python 3.9+
- PostgreSQL 12+
- Redis 6+
- Alpha Vantage API key (free tier)

### Installation

1. **Clone and navigate to ml-service**
```bash
cd bayesvest/ml-service
```

2. **Create virtual environment**
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env with your configuration
```

Required environment variables:
- `ALPHA_VANTAGE_API_KEY`: Your Alpha Vantage API key
- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_HOST`, `REDIS_PORT`: Redis configuration

5. **Initialize database**
```bash
# Database tables will be created automatically on first run
python main.py
```

## Usage

### Starting the Service

**Development Mode**
```bash
python main.py
# or
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Production Mode**
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

### API Documentation

Once running, visit:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Key Endpoints

#### Get Prediction
```bash
POST /predictions/predict
{
  "symbol": "AAPL",
  "risk_profile": "moderate",
  "investment_horizon_days": 30
}
```

Response includes:
- Current price data
- Technical indicators
- Price prediction with confidence intervals
- Investment recommendation (buy/sell/hold)
- Position size suggestion
- Reasoning and factors

#### Batch Predictions
```bash
POST /predictions/batch
{
  "symbols": ["AAPL", "MSFT", "GOOGL"],
  "risk_profile": "aggressive"
}
```

#### List Available Stocks
```bash
GET /predictions/stocks?market=all
# market options: all, nigerian, us
```

#### Health Check
```bash
GET /health
```

## Scheduled Jobs

The service runs two automated daily jobs:

### 1. Data Update (01:00 daily)
- Fetches latest stock data from Alpha Vantage
- Updates database with new OHLCV data
- Optimized for free tier (500 API calls/day)

### 2. Batch Predictions (02:00 daily)
- Generates predictions for all stocks
- Creates recommendations for each risk profile
- Updates cache for fast API responses

## Project Structure

```
ml-service/
├── app/
│   ├── api/                    # API endpoints
│   │   ├── predictions.py      # Prediction routes
│   │   └── health.py           # Health check routes
│   ├── core/                   # Core configuration
│   │   ├── config.py           # Settings management
│   │   └── logging.py          # Logging setup
│   ├── db/                     # Database
│   │   └── session.py          # DB connection & sessions
│   ├── models/                 # Database models
│   │   └── database.py         # SQLAlchemy models
│   ├── schemas/                # Pydantic schemas
│   │   └── predictions.py      # Request/response models
│   ├── services/               # Business logic
│   │   ├── alpha_vantage.py    # API client
│   │   ├── prediction_engine.py # Prophet predictions
│   │   ├── recommendation_engine.py # Investment advice
│   │   ├── technical_analysis.py    # Indicators
│   │   └── data_fetcher.py     # Batch data updates
│   └── utils/                  # Utilities
│       ├── cache.py            # Redis caching
│       └── scheduler.py        # Job scheduling
├── data/                       # Data storage (gitignored)
├── logs/                       # Log files (gitignored)
├── tests/                      # Test files
├── main.py                     # Application entry point
├── requirements.txt            # Python dependencies
└── .env.example                # Example environment config
```

## Alpha Vantage Free Tier Optimization

The service is optimized for Alpha Vantage's free tier:
- **5 API calls/minute**: Built-in rate limiter
- **500 API calls/day**: Smart caching and batch processing
- **30 stocks**: Balanced stock universe (15 Nigerian + 15 US)

### Daily API Usage Breakdown
- Initial data fetch: ~30 calls (one-time)
- Daily updates: ~30 calls
- Real-time quotes (cached): ~20 calls
- Buffer for on-demand requests: ~420 calls

## Caching Strategy

- **Stock Data**: 1 hour TTL
- **Predictions**: 24 hour TTL
- **Company Overview**: 24 hour TTL
- **Real-time Quotes**: 5 minute TTL

## Database Schema

### Main Tables
- `stock_data`: Historical OHLCV data
- `predictions`: Prophet price predictions
- `recommendations`: Risk-adjusted investment advice
- `model_metadata`: Model training information
- `api_logs`: API request logs for monitoring

## Testing

```bash
# Run tests
pytest

# With coverage
pytest --cov=app tests/

# Specific test file
pytest tests/test_prediction_engine.py
```

## Monitoring

### Logs
- Location: `logs/bayesvest.log`
- Rotation: 500 MB
- Retention: 10 days

### Health Check
```bash
curl http://localhost:8000/health
```

Returns status of:
- Database connection
- Redis connection
- Alpha Vantage API availability

## Integration with Node.js Backend

The ML service exposes REST endpoints that your Node.js backend can call:

```javascript
// Example: Get prediction from Node.js
const response = await fetch('http://localhost:8000/predictions/predict', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    symbol: 'AAPL',
    risk_profile: 'moderate',
    investment_horizon_days: 30
  })
});

const prediction = await response.json();
```

## Environment Variables Reference

```bash
# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_DEBUG=True
API_WORKERS=4

# Alpha Vantage
ALPHA_VANTAGE_API_KEY=your_key_here

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/bayesvest

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Stock Universe (comma-separated)
NIGERIAN_STOCKS=DANGCEM,MTNN,NESTLE...
US_STOCKS=AAPL,MSFT,GOOGL...

# Batch Processing Times
DATA_UPDATE_TIME=01:00
BATCH_PREDICTION_TIME=02:00
```

## Contributing

1. Fork the repository
2. Create feature branch
3. Make changes
4. Add tests
5. Submit pull request

## License

MIT License

## Support

For issues or questions:
- Check `/docs` endpoint for API documentation
- Review logs in `logs/bayesvest.log`
- Check health status at `/health`

---

**Note**: This is a development/MVP implementation. For production deployment:
1. Add proper authentication/authorization
2. Set up production database (not SQLite)
3. Configure proper logging/monitoring (e.g., Sentry)
4. Add comprehensive testing
5. Review and comply with financial advisory regulations
6. Consider rate limiting for API endpoints
7. Add proper error handling and retry logic
