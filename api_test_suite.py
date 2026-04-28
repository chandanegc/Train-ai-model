import requests
import json
import time

# --- Configurations ---
INGESTION_URL = "http://localhost:3000/api/gps"
PREDICTION_URL = "http://localhost:5000/api"

def print_result(name, response):
    print(f"\n{'='*20} {name} {'='*20}")
    print(f"Status Code: {response.status_code}")
    try:
        print(json.dumps(response.json(), indent=2))
    except:
        print(response.text)

def test_ingestion_api():
    print("\n--- Testing Ingestion API (Port 3000) ---")
    
    # 1. Health Check
    r = requests.get(f"{INGESTION_URL}/health")
    print_result("Health Check", r)

    # 2. Single Ingest Payload
    single_payload = {
        "user_id": "test_user_001",
        "vin": "VIN_API_TEST",
        "location": {
            "type": "Point",
            "coordinates": [77.2090, 28.6139]
        },
        "accuracy": 10,
        "speed": 0.5,
        "gps_TimeStamp": int(time.time() * 1000)
    }
    r = requests.post(f"{INGESTION_URL}/ingest", json=single_payload)
    print_result("Single Ingest", r)

    # 3. Batch Ingest Payload
    batch_payload = {
        "data": [
            {
                "user_id": "test_user_002",
                "vin": "VIN_BATCH_01",
                "location": {"type": "Point", "coordinates": [77.3, 28.5]},
                "accuracy": 12,
                "speed": 45,
                "gps_TimeStamp": int(time.time() * 1000)
            },
            {
                "user_id": "test_user_002",
                "vin": "VIN_BATCH_01",
                "location": {"type": "Point", "coordinates": [77.31, 28.51]},
                "accuracy": 15,
                "speed": 50,
                "gps_TimeStamp": int(time.time() * 1000) + 10000
            }
        ]
    }
    r = requests.post(f"{INGESTION_URL}/ingest/batch", json=batch_payload)
    print_result("Batch Ingest", r)

def test_prediction_api():
    print("\n--- Testing Prediction API (Port 5000) ---")

    # 1. Prediction (Next Location)
    predict_payload = {
        "current_location": "HOME",
        "time_of_day": "morning"
    }
    r = requests.post(f"{PREDICTION_URL}/predict-location", json=predict_payload)
    print_result("Predict Location", r)

    # 2. User Routine
    r = requests.get(f"{PREDICTION_URL}/user-routine")
    print_result("Get Routine", r)

    # 3. Anomaly Detection
    anomaly_payload = {
        "current_location": "HOME",
        "next_location": "OTHER",
        "time_of_day": "night",
        "threshold": 0.05
    }
    r = requests.post(f"{PREDICTION_URL}/detect-anomaly", json=anomaly_payload)
    print_result("Detect Anomaly", r)

    # 4. Classify Place (Model 1)
    classify_payload = {
        "center_lat": 28.6139,
        "center_lng": 77.2090,
        "visit_count": 100,
        "avg_duration": 36000,
        "night_visit_count": 80,
        "day_visit_count": 20,
        "weekday_ratio": 0.8,
        "weekend_ratio": 0.2
    }
    r = requests.post(f"{PREDICTION_URL}/classify-place", json=classify_payload)
    print_result("Classify Place", r)

if __name__ == "__main__":
    test_prediction_api()
    
    print("\n--- Note: Ingestion API requires MongoDB to be connected ---")
    test_ingestion_api()
