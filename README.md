# GPS Mobility Intelligence System

A scalable backend system that collects continuous GPS + telemetry data, detects user movement patterns, identifies important locations automatically, and predicts user behavior using machine learning.

---

## 🏗️ Architecture

```
┌─────────────────────┐
│  Data Ingestion API  │  ← Node.js / Express / MongoDB
│   (Port 3000)        │
└──────────┬──────────┘
           │ Raw GPS Data
           ▼
┌─────────────────────┐
│   MongoDB Storage    │  ← gps_data collection
│                      │
└──────────┬──────────┘
           │ Batch Processing
           ▼
┌─────────────────────────────────────────────┐
│         Python Processing Pipeline           │
│                                              │
│  Clean → Classify → Stay Points → Cluster   │
│       → Label → Features                     │
└──────────┬──────────────────────────────────┘
           │ Feature Vectors
           ▼
┌─────────────────────┐
│   ML Training        │
│  • RandomForest      │  ← Place Classification
│  • Markov Chain      │  ← Next Location Prediction
└──────────┬──────────┘
           │ Trained Models
           ▼
┌─────────────────────┐
│  Prediction API      │  ← Flask (Port 5000)
│  /predict-location   │
│  /user-routine       │
│  /classify-place     │
│  /detect-anomaly     │
└─────────────────────┘
```

---

## 📁 Project Structure

```
gps-mobility-intelligence/
├── ingestion-api/              # Node.js API
│   ├── package.json
│   ├── .env.example
│   └── src/
│       ├── server.js           # Express server
│       ├── config/db.js        # MongoDB connection
│       ├── models/GpsData.js   # Mongoose schema
│       ├── routes/gps.js       # API routes
│       ├── middleware/validator.js
│       └── utils/
│           ├── enrichment.js   # Field auto-population
│           └── logger.js       # Winston logger
│
├── processing/                 # Python pipeline
│   ├── config.py               # Central configuration
│   ├── utils.py                # Haversine, timestamps, etc.
│   ├── data_cleaner.py         # Step 1: Clean data
│   ├── movement_classifier.py  # Step 2: STAY/WALK/DRIVE
│   ├── stay_detector.py        # Step 3: Stay point detection
│   ├── location_clusterer.py   # Step 4: DBSCAN clustering
│   ├── place_labeler.py        # Step 5: HOME/OFFICE/OTHER
│   ├── feature_engineer.py     # Step 6: ML features
│   ├── pipeline.py             # Orchestrator + demo data
│   └── requirements.txt
│
├── ml/                         # Machine Learning
│   ├── train_place_classifier.py  # Model 1: RandomForest
│   ├── train_next_location.py     # Model 2: Markov Chain
│   ├── predict.py                 # Unified predictor
│   ├── requirements.txt
│   └── models/                    # Saved models (auto-created)
│
├── prediction-api/             # Flask REST API
│   ├── app.py                  # Flask application
│   ├── routes/predictions.py   # Prediction endpoints
│   └── requirements.txt
│
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites

- **Node.js** ≥ 18
- **Python** ≥ 3.9
- **MongoDB** ≥ 6.0

### 1. Start MongoDB

```bash
mongod --dbpath /data/db
```

### 2. Setup & Start Ingestion API

```bash
cd ingestion-api
cp .env.example .env
npm install
npm run dev
```

Server runs at `http://localhost:3000`

### 3. Install Python Dependencies

```bash
cd processing
pip install -r requirements.txt
```

### 4. Run Processing Pipeline (Demo)

```bash
cd processing
python pipeline.py --demo --output ../results.json
```

### 5. Train ML Models

```bash
cd ml
python train_place_classifier.py --num-users 20
python train_next_location.py --num-users 20
```

### 6. Start Prediction API

```bash
cd prediction-api
pip install -r requirements.txt
python app.py
```

API runs at `http://localhost:5000`

---

## 📡 API Reference

### Ingestion API (Node.js — Port 3000)

#### `POST /api/gps/ingest` — Single GPS Point

```json
{
  "user_id": "user_001",
  "vin": "VIN123",
  "location": {
    "type": "Point",
    "coordinates": [77.2090, 28.6139]
  },
  "accuracy": 10,
  "speed": 0.5,
  "gps_TimeStamp": 1700000000
}
```

#### `POST /api/gps/ingest/batch` — Batch Ingestion (up to 10K)

```json
{
  "data": [
    { "user_id": "user_001", "vin": "VIN123", ... },
    { "user_id": "user_001", "vin": "VIN123", ... }
  ]
}
```

#### `GET /api/gps/user/:userId` — User Data (Paginated)

```
GET /api/gps/user/user_001?page=1&limit=100&activity_type=STAY
```

#### `GET /api/gps/stats/:userId` — User Statistics

---

### Prediction API (Flask — Port 5000)

#### `POST /api/predict-location` — Next Location

```json
{
  "current_location": "HOME",
  "time_of_day": "morning",
  "top_k": 3
}
```

**Response:**

```json
{
  "success": true,
  "data": {
    "current": "HOME",
    "most_likely": "OFFICE",
    "predictions": [
      { "location": "OFFICE", "probability": 0.85 },
      { "location": "OTHER", "probability": 0.15 }
    ]
  }
}
```

#### `GET /api/user-routine` — Daily Routine

**Response:**

```json
{
  "success": true,
  "data": {
    "daily_routine": {
      "night": { "predicted_location": "HOME", "confidence": 0.95 },
      "morning": { "predicted_location": "OFFICE", "confidence": 0.85 },
      "afternoon": { "predicted_location": "OFFICE", "confidence": 0.80 },
      "evening": { "predicted_location": "HOME", "confidence": 0.90 }
    },
    "pattern_summary": "HOME → OFFICE → OFFICE → HOME"
  }
}
```

#### `POST /api/classify-place` — Classify Location Cluster

```json
{
  "center_lat": 28.6139,
  "center_lng": 77.2090,
  "visit_count": 50,
  "avg_duration": 28800,
  "night_visit_count": 30,
  "day_visit_count": 20,
  "weekday_ratio": 0.6,
  "weekend_ratio": 0.4
}
```

#### `POST /api/detect-anomaly` — Anomaly Detection

```json
{
  "current_location": "HOME",
  "next_location": "OTHER",
  "time_of_day": "night"
}
```

---

## 🔬 Processing Pipeline Details

| Step | Module | Description |
|------|--------|-------------|
| 1 | `data_cleaner.py` | Remove accuracy > 50m, duplicates, invalid coords |
| 2 | `movement_classifier.py` | Classify STAY/WALK/DRIVE by speed |
| 3 | `stay_detector.py` | Group STAY points (< 100m, ≥ 10 min) |
| 4 | `location_clusterer.py` | DBSCAN clustering (haversine, 150m eps) |
| 5 | `place_labeler.py` | Rule-based: HOME (night), OFFICE (weekday day) |
| 6 | `feature_engineer.py` | Visit counts, durations, ratios, entropy |

---

## 🤖 ML Models

### Model 1: Place Classifier (RandomForest)

- **Input**: 12 cluster features
- **Output**: HOME / OFFICE / OTHER
- **Algorithm**: RandomForestClassifier (balanced, 100 trees)
- **Features**: visit_count, avg_duration, night_ratio, weekday_ratio, hour_entropy, peak_hour, etc.

### Model 2: Next Location Predictor (Markov Chain)

- **Input**: Current location + time of day
- **Output**: Ranked next locations with probabilities
- **Algorithm**: First-order Markov Chain with time-aware transitions
- **Upgrade path**: LSTM for deeper sequence modeling

---

## 📊 Scaling Strategy (1M+ Users)

- **Batch processing**: Daily jobs per user partition
- **Indexing**: Compound indexes on `(user_id, gps_TimeStamp)`
- **TTL**: Auto-expire raw GPS data after 90 days
- **Caching**: Precomputed cluster features and predictions
- **Rate limiting**: 1000 req/15min on ingestion API
- **Optional**: Kafka for streaming, Spark for batch ETL

---

## 🔐 Privacy & Security

- SHA-256 user_id hashing (with salt)
- Helmet.js security headers
- CORS configuration
- Rate limiting
- Input validation (Joi)
- GDPR-ready architecture

---

## 📝 License

MIT
