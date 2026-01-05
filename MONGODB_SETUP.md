# MongoDB Setup for BayesVest ML Service

## Quick MongoDB Setup

### Option 1: Local MongoDB Installation

#### Ubuntu/Debian:
```bash
# Import MongoDB public GPG key
wget -qO - https://www.mongodb.org/static/pgp/server-7.0.asc | sudo apt-key add -

# Add MongoDB repository
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu $(lsb_release -sc)/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list

# Update and install
sudo apt-get update
sudo apt-get install -y mongodb-org

# Start MongoDB
sudo systemctl start mongod
sudo systemctl enable mongod

# Verify
mongosh --eval "db.adminCommand('ping')"
```

#### macOS (with Homebrew):
```bash
# Install MongoDB
brew tap mongodb/brew
brew install mongodb-community@7.0

# Start MongoDB
brew services start mongodb-community@7.0

# Verify
mongosh --eval "db.adminCommand('ping')"
```

#### Windows:
1. Download MongoDB Community Server from https://www.mongodb.com/try/download/community
2. Run the installer
3. MongoDB will run as a Windows Service automatically
4. Verify with: `mongosh --eval "db.adminCommand('ping')"`

### Option 2: MongoDB Atlas (Free Cloud Database)

**Recommended for production and easy setup!**

1. **Sign up** at https://www.mongodb.com/cloud/atlas/register
2. **Create a free cluster** (M0 tier - no credit card required)
3. **Configure access:**
   - Add IP address: `0.0.0.0/0` (allow from anywhere) or your specific IP
   - Create database user with username and password
4. **Get connection string:**
   - Click "Connect" → "Connect your application"
   - Copy the connection string
   - Replace `<password>` with your database user password
   
Example connection string:
```
mongodb+srv://bayesvest_user:YOUR_PASSWORD@cluster0.xxxxx.mongodb.net/bayesvest?retryWrites=true&w=majority
```

5. **Update .env file:**
```bash
DATABASE_URL=mongodb+srv://bayesvest_user:YOUR_PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
DATABASE_NAME=bayesvest
```

### Option 3: Docker

```bash
# Run MongoDB in Docker
docker run -d \
  --name bayesvest-mongo \
  -p 27017:27017 \
  -v bayesvest_data:/data/db \
  -e MONGO_INITDB_DATABASE=bayesvest \
  mongo:7.0

# Verify
docker exec -it bayesvest-mongo mongosh --eval "db.adminCommand('ping')"
```

**Connection string for Docker:**
```bash
DATABASE_URL=mongodb://localhost:27017
DATABASE_NAME=bayesvest
```

## Database Configuration

Your `.env` file should have:

```bash
# For local MongoDB
DATABASE_URL=mongodb://localhost:27017
DATABASE_NAME=bayesvest

# For MongoDB Atlas (cloud)
DATABASE_URL=mongodb+srv://username:password@cluster.xxxxx.mongodb.net/?retryWrites=true&w=majority
DATABASE_NAME=bayesvest

# For Docker
DATABASE_URL=mongodb://localhost:27017
DATABASE_NAME=bayesvest
```

## Collections Created Automatically

When you run the service, Beanie ODM will automatically create these collections:

1. **stock_data** - Historical OHLCV price data
2. **predictions** - ML price predictions
3. **recommendations** - Investment recommendations
4. **model_metadata** - Model training information
5. **api_logs** - API request logs

Indexes are created automatically for optimal performance.

## Verify Setup

```bash
# Connect to MongoDB
mongosh

# Switch to bayesvest database
use bayesvest

# Check collections (after running the service)
show collections

# View a sample document
db.stock_data.findOne()

# Count documents
db.stock_data.countDocuments()
```

## MongoDB vs PostgreSQL Differences

### Advantages of MongoDB for This Project:

1. **Flexible Schema**: Easy to add new fields without migrations
2. **JSON-Native**: Natural fit for nested prediction data and indicators
3. **Simpler Setup**: No migrations, auto-creates collections
4. **Better for Time Series**: Optimized for stock data queries
5. **Easy Scaling**: Built-in sharding support
6. **Free Tier**: MongoDB Atlas offers generous free tier

### What Changed:

- ✅ SQLAlchemy → Beanie ODM
- ✅ PostgreSQL → MongoDB
- ✅ Relations → Embedded documents where appropriate
- ✅ Migrations → Auto-schema creation
- ✅ `db.query()` → `await Model.find()`

## Troubleshooting

### Connection Refused
```bash
# Check if MongoDB is running
sudo systemctl status mongod  # Linux
brew services list  # macOS

# Check port
sudo lsof -i :27017
```

### Authentication Failed
```bash
# For MongoDB Atlas, check:
# 1. Username and password are correct
# 2. IP whitelist includes your IP
# 3. Database user has read/write permissions
```

### Slow Queries
```bash
# MongoDB automatically creates indexes from our models
# But you can verify:
mongosh
use bayesvest
db.stock_data.getIndexes()
```

## Next Steps

After MongoDB is set up:

1. ✅ Update `.env` with your DATABASE_URL
2. ✅ Start the ML service: `python main.py`
3. ✅ Collections will be created automatically
4. ✅ Run initial data fetch (see SETUP.md)
5. ✅ Test API endpoints

MongoDB is now ready to power your BayesVest ML service! 🚀
