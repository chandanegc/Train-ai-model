# 📱 GPS Mobility Intelligence System - Usage Guide

Is guide mein bataya gaya hai ki is system ko setup, run aur train kaise karna hai.

---

## 🚀 1. Setup & Installation

### Prerequisites
- **Node.js** (v18+)
- **Python** (v3.9+)
- **MongoDB** (Local ya Atlas)

### Python Dependencies Install Karein
```powershell
pip install pandas scikit-learn numpy joblib flask flask-cors pymongo
```

### Node.js Dependencies Install Karein
```powershell
cd ingestion-api
npm install
```

---

## 📥 2. Data Ingestion (Data Kaise Dalein?)

Aap do tarikon se data system mein daal sakte hain:

### Option A: Bulk Import (Local File se) - **BEST FOR TRAINING**
Agar aapke paas CSV ya JSON file hai, to use bina kisi API ke direct process karein:
```powershell
cd processing
python bulk_import.py "path/to/your_file.json"
```
*Note: Yeh script automatically clusters (Home/Office) detect kar legi.*

### Option B: Real-time API (Postman ya App se)
1. Ingestion API start karein: `cd ingestion-api && node src/server.js` (Port 3000)
2. `POST http://localhost:3000/api/gps/ingest` par data bhein.

---

## 🧠 3. Model Training (Training Kaise Karein?)

Data process hone ke baad (Step 2 ke baad), models ko train karna zaroori hai:

### Step 1: Place Classifier Train Karein
Yeh model pehchanega ki konsi jagah HOME hai aur konsi OFFICE.
```powershell
python ml/train_place_classifier.py --num-users 10
```

### Step 2: Next Location Predictor Train Karein
Yeh model seekhega ki user agle baar kahan jayega.
```powershell
python ml/train_next_location.py --num-users 10
```

*Donno scripts chalne ke baad `ml/models/` folder mein `.joblib` files update ho jayengi.*

---

## 📡 4. Serving Predictions (Result Kaise Dekhein?)

Jab training poori ho jaye, Intelligence API start karein:

```powershell
cd prediction-api
python app.py
```
*Port 5000 par Flask server start ho jayega.*

---

## 🛠️ 5. API Reference (Important Endpoints)

### A. Location Prediction
**Endpoint:** `POST http://localhost:5000/api/predict-location`
**Body:**
```json
{
  "current_location": "HOME",
  "time_of_day": "morning"
}
```

### B. User Routine
**Endpoint:** `GET http://localhost:5000/api/user-routine`
**Kaam:** Pure din ka schedule dikhata hai.

### C. Anomaly Detection
**Endpoint:** `POST http://localhost:5000/api/detect-anomaly`
**Body:**
```json
{
  "current_location": "HOME",
  "next_location": "OTHER"
}
```

---

## 🧪 6. Testing with Dummy Data (Quick Demo)

Agar aapko turant test karna hai bina kisi real data ke:

1. **Dummy Data Banayein**: `python processing/generate_massive_data.py`
2. **Process Karein**: `python processing/bulk_import.py massive_training_data.json`
3. **Train Karein**: `python ml/train_place_classifier.py` aur `python ml/train_next_location.py`
4. **API Chalaein**: `python prediction-api/app.py`

---

## 📂 Project Structure
- `/ingestion-api`: Node.js (Data collector)
- `/processing`: Python (Clean, Cluster, Label)
- `/ml`: Model Training Scripts
- `/prediction-api`: Flask (Prediction Server)

---

**Happy Coding!** 🚀
