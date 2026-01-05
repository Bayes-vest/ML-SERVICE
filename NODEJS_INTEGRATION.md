# Node.js Backend Integration Guide

This guide shows how to integrate the BayesVest ML Service with your Node.js/Express backend.

## Overview

The ML service exposes RESTful endpoints that your Node.js backend calls to get predictions and recommendations. Your backend handles:
- User authentication
- User profile management
- Storing user's risk preferences
- Caching ML responses (optional)
- Combining ML data with user data

## Setup

### 1. Install HTTP Client

```bash
npm install axios
# or
npm install node-fetch
```

### 2. Create ML Service Client

Create `services/mlService.js`:

```javascript
const axios = require('axios');

class MLService {
  constructor() {
    this.baseURL = process.env.ML_SERVICE_URL || 'http://localhost:8000';
    this.client = axios.create({
      baseURL: this.baseURL,
      timeout: 30000, // 30 seconds (ML predictions can take time)
      headers: {
        'Content-Type': 'application/json'
      }
    });
  }

  /**
   * Get prediction for a single stock
   */
  async getPrediction(symbol, riskProfile, horizonDays = 30) {
    try {
      const response = await this.client.post('/predictions/predict', {
        symbol: symbol.toUpperCase(),
        risk_profile: riskProfile,
        investment_horizon_days: horizonDays
      });
      
      return {
        success: true,
        data: response.data
      };
    } catch (error) {
      console.error('ML Service error:', error.message);
      return {
        success: false,
        error: error.response?.data?.detail || error.message
      };
    }
  }

  /**
   * Get batch predictions for multiple stocks
   */
  async getBatchPredictions(symbols, riskProfile) {
    try {
      const response = await this.client.post('/predictions/batch', {
        symbols: symbols.map(s => s.toUpperCase()),
        risk_profile: riskProfile
      });
      
      return {
        success: true,
        data: response.data
      };
    } catch (error) {
      console.error('ML Service batch error:', error.message);
      return {
        success: false,
        error: error.response?.data?.detail || error.message
      };
    }
  }

  /**
   * Get list of available stocks
   */
  async getStocks(market = 'all') {
    try {
      const response = await this.client.get('/predictions/stocks', {
        params: { market }
      });
      
      return {
        success: true,
        data: response.data
      };
    } catch (error) {
      console.error('ML Service stocks error:', error.message);
      return {
        success: false,
        error: error.response?.data?.detail || error.message
      };
    }
  }

  /**
   * Health check
   */
  async healthCheck() {
    try {
      const response = await this.client.get('/health');
      return response.data;
    } catch (error) {
      return {
        status: 'unhealthy',
        error: error.message
      };
    }
  }
}

module.exports = new MLService();
```

## Express Route Examples

### routes/predictions.js

```javascript
const express = require('express');
const router = express.Router();
const mlService = require('../services/mlService');
const { authenticate } = require('../middleware/auth');

/**
 * GET /api/predictions/:symbol
 * Get prediction for a stock based on user's risk profile
 */
router.get('/:symbol', authenticate, async (req, res) => {
  try {
    const { symbol } = req.params;
    const { horizonDays } = req.query;
    
    // Get user's risk profile from database
    const userProfile = await getUserProfile(req.user.id);
    
    const result = await mlService.getPrediction(
      symbol,
      userProfile.riskProfile,
      horizonDays ? parseInt(horizonDays) : 30
    );
    
    if (!result.success) {
      return res.status(500).json({
        error: 'Failed to get prediction',
        detail: result.error
      });
    }
    
    // Optionally cache the result in your database
    await cachePrediction(req.user.id, symbol, result.data);
    
    res.json(result.data);
  } catch (error) {
    console.error('Prediction route error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

/**
 * POST /api/predictions/batch
 * Get predictions for user's watchlist
 */
router.post('/batch', authenticate, async (req, res) => {
  try {
    const { symbols } = req.body;
    
    if (!symbols || !Array.isArray(symbols)) {
      return res.status(400).json({ error: 'Invalid symbols array' });
    }
    
    const userProfile = await getUserProfile(req.user.id);
    
    const result = await mlService.getBatchPredictions(
      symbols,
      userProfile.riskProfile
    );
    
    if (!result.success) {
      return res.status(500).json({
        error: 'Failed to get batch predictions',
        detail: result.error
      });
    }
    
    res.json(result.data);
  } catch (error) {
    console.error('Batch prediction error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

/**
 * GET /api/predictions/stocks
 * Get available stocks
 */
router.get('/stocks', async (req, res) => {
  try {
    const { market } = req.query;
    
    const result = await mlService.getStocks(market);
    
    if (!result.success) {
      return res.status(500).json({
        error: 'Failed to get stocks',
        detail: result.error
      });
    }
    
    res.json(result.data);
  } catch (error) {
    console.error('Stocks route error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

module.exports = router;
```

### routes/portfolio.js

```javascript
const express = require('express');
const router = express.Router();
const mlService = require('../services/mlService');
const { authenticate } = require('../middleware/auth');

/**
 * GET /api/portfolio/recommendations
 * Get recommendations for user's portfolio
 */
router.get('/recommendations', authenticate, async (req, res) => {
  try {
    // Get user's portfolio holdings
    const portfolio = await getPortfolio(req.user.id);
    const symbols = portfolio.map(holding => holding.symbol);
    
    // Get user's risk profile
    const userProfile = await getUserProfile(req.user.id);
    
    // Get predictions for all holdings
    const result = await mlService.getBatchPredictions(
      symbols,
      userProfile.riskProfile
    );
    
    if (!result.success) {
      return res.status(500).json({
        error: 'Failed to get portfolio recommendations'
      });
    }
    
    // Combine with user's holdings data
    const recommendations = result.data.predictions.map(pred => {
      const holding = portfolio.find(h => h.symbol === pred.symbol);
      return {
        ...pred,
        currentShares: holding.shares,
        currentValue: holding.shares * pred.current_price.current_price,
        purchasePrice: holding.purchasePrice,
        profitLoss: (pred.current_price.current_price - holding.purchasePrice) * holding.shares
      };
    });
    
    res.json({
      portfolio: recommendations,
      totalValue: recommendations.reduce((sum, r) => sum + r.currentValue, 0),
      totalProfitLoss: recommendations.reduce((sum, r) => sum + r.profitLoss, 0)
    });
  } catch (error) {
    console.error('Portfolio recommendations error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

module.exports = router;
```

## Database Schema (Example)

Add these fields to your User/Profile model:

```javascript
// User Profile Schema (MongoDB example)
const userProfileSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User',
    required: true
  },
  riskProfile: {
    type: String,
    enum: ['conservative', 'moderate', 'aggressive', 'very_aggressive'],
    default: 'moderate'
  },
  investmentGoals: [{
    type: String
  }],
  investmentHorizonDays: {
    type: Number,
    default: 365
  },
  preferredMarkets: [{
    type: String,
    enum: ['nigerian', 'us']
  }],
  watchlist: [{
    symbol: String,
    addedAt: Date
  }],
  createdAt: {
    type: Date,
    default: Date.now
  }
});

// Prediction Cache Schema (optional - to reduce ML service calls)
const predictionCacheSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User'
  },
  symbol: {
    type: String,
    required: true
  },
  riskProfile: {
    type: String,
    required: true
  },
  prediction: {
    type: Object,
    required: true
  },
  cachedAt: {
    type: Date,
    default: Date.now,
    expires: 86400 // TTL: 24 hours
  }
});
```

## Caching Strategy

### Option 1: Application-Level Cache (Redis)

```javascript
const redis = require('redis');
const client = redis.createClient();

async function getCachedPrediction(symbol, riskProfile) {
  const key = `prediction:${symbol}:${riskProfile}`;
  const cached = await client.get(key);
  
  if (cached) {
    return JSON.parse(cached);
  }
  
  return null;
}

async function cachePrediction(symbol, riskProfile, data) {
  const key = `prediction:${symbol}:${riskProfile}`;
  await client.setEx(key, 86400, JSON.stringify(data)); // 24 hour TTL
}

// Updated route with caching
router.get('/:symbol', authenticate, async (req, res) => {
  const { symbol } = req.params;
  const userProfile = await getUserProfile(req.user.id);
  
  // Check cache first
  let prediction = await getCachedPrediction(symbol, userProfile.riskProfile);
  
  if (!prediction) {
    // Cache miss - call ML service
    const result = await mlService.getPrediction(
      symbol,
      userProfile.riskProfile
    );
    
    if (result.success) {
      prediction = result.data;
      await cachePrediction(symbol, userProfile.riskProfile, prediction);
    }
  }
  
  res.json(prediction);
});
```

### Option 2: Database Cache (MongoDB)

```javascript
async function getCachedPrediction(userId, symbol, riskProfile) {
  const cached = await PredictionCache.findOne({
    userId,
    symbol,
    riskProfile,
    cachedAt: { $gte: new Date(Date.now() - 24 * 60 * 60 * 1000) }
  });
  
  return cached ? cached.prediction : null;
}
```

## Error Handling

```javascript
// middleware/errorHandler.js
function mlServiceErrorHandler(error, req, res, next) {
  if (error.code === 'ECONNREFUSED') {
    return res.status(503).json({
      error: 'ML service unavailable',
      message: 'Please try again later'
    });
  }
  
  if (error.response?.status === 404) {
    return res.status(404).json({
      error: 'Stock not found',
      message: 'The requested stock symbol is not available'
    });
  }
  
  next(error);
}
```

## Health Check Integration

```javascript
// Add to your existing health check endpoint
router.get('/health', async (req, res) => {
  const mlHealth = await mlService.healthCheck();
  
  res.json({
    status: 'ok',
    timestamp: new Date(),
    services: {
      database: await checkDatabase(),
      redis: await checkRedis(),
      mlService: mlHealth.status
    }
  });
});
```

## Environment Variables

Add to your `.env`:

```bash
# ML Service
ML_SERVICE_URL=http://localhost:8000
ML_SERVICE_TIMEOUT=30000
ML_CACHE_TTL=86400
```

## Testing

```javascript
// tests/mlService.test.js
const mlService = require('../services/mlService');

describe('ML Service Integration', () => {
  test('should get prediction for valid symbol', async () => {
    const result = await mlService.getPrediction('AAPL', 'moderate');
    
    expect(result.success).toBe(true);
    expect(result.data).toHaveProperty('symbol');
    expect(result.data).toHaveProperty('prediction');
    expect(result.data).toHaveProperty('recommendation');
  });
  
  test('should handle invalid symbol gracefully', async () => {
    const result = await mlService.getPrediction('INVALID', 'moderate');
    
    expect(result.success).toBe(false);
    expect(result.error).toBeDefined();
  });
});
```

## Production Considerations

### 1. Service Discovery
If deploying separately, use environment-based URLs:

```javascript
const ML_SERVICE_URL = process.env.NODE_ENV === 'production'
  ? 'https://ml.bayesvest.com'
  : 'http://localhost:8000';
```

### 2. Retry Logic
```javascript
const axios = require('axios');
const axiosRetry = require('axios-retry');

axiosRetry(axios, {
  retries: 3,
  retryDelay: axiosRetry.exponentialDelay,
  retryCondition: (error) => {
    return axiosRetry.isNetworkOrIdempotentRequestError(error)
      || error.response?.status === 503;
  }
});
```

### 3. Circuit Breaker
```javascript
const CircuitBreaker = require('opossum');

const breaker = new CircuitBreaker(mlService.getPrediction, {
  timeout: 30000,
  errorThresholdPercentage: 50,
  resetTimeout: 30000
});

breaker.on('open', () => {
  console.error('ML Service circuit breaker opened');
});
```

### 4. Monitoring
```javascript
const { Counter, Histogram } = require('prom-client');

const mlRequestCounter = new Counter({
  name: 'ml_service_requests_total',
  help: 'Total ML service requests',
  labelNames: ['endpoint', 'status']
});

const mlRequestDuration = new Histogram({
  name: 'ml_service_request_duration_seconds',
  help: 'ML service request duration',
  labelNames: ['endpoint']
});
```

## Summary

This integration guide provides:
- ✅ Complete ML service client
- ✅ Express route examples
- ✅ Database schema suggestions
- ✅ Caching strategies
- ✅ Error handling
- ✅ Health checks
- ✅ Testing examples
- ✅ Production considerations

Your Node.js backend is now ready to use the ML service! 🚀
