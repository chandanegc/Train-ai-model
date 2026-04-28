import json
import random
import time

def generate_gps_sequence(user_id, home_coords, office_coords):
    records = []
    start_ts = 1714330800000  # Start from a fixed timestamp
    
    for day in range(3):
        base_ts = start_ts + (day * 86400 * 1000)
        
        # 💤 Night at Home (00:00 to 08:00) - Stay Point 1
        for i in range(0, 48): # Every 10 mins
            ts = base_ts + (i * 10 * 60 * 1000)
            records.append({
                "user_id": user_id,
                "vin": "VIN_DEMO_001",
                "location": {
                    "type": "Point",
                    "coordinates": [
                        home_coords[1] + random.uniform(-0.0001, 0.0001), 
                        home_coords[0] + random.uniform(-0.0001, 0.0001)
                    ]
                },
                "accuracy": random.uniform(5, 15),
                "speed": random.uniform(0, 0.5), # Low speed = STAY
                "gps_TimeStamp": ts
            })

        # 🚗 Commute to Office (08:00 to 09:00)
        commute_start = base_ts + (48 * 10 * 60 * 1000)
        for i in range(0, 6): # Every 10 mins
            ts = commute_start + (i * 10 * 60 * 1000)
            frac = i / 6
            lat = home_coords[0] + frac * (office_coords[0] - home_coords[0])
            lng = home_coords[1] + frac * (office_coords[1] - home_coords[1])
            records.append({
                "user_id": user_id,
                "vin": "VIN_DEMO_001",
                "location": {"type": "Point", "coordinates": [lng, lat]},
                "accuracy": random.uniform(10, 30),
                "speed": random.uniform(30, 60), # High speed = DRIVE
                "gps_TimeStamp": ts
            })

        # 💼 At Office (09:00 to 18:00) - Stay Point 2
        office_start = commute_start + (6 * 10 * 60 * 1000)
        for i in range(0, 54): # Every 10 mins
            ts = office_start + (i * 10 * 60 * 1000)
            records.append({
                "user_id": user_id,
                "vin": "VIN_DEMO_001",
                "location": {
                    "type": "Point",
                    "coordinates": [
                        office_coords[1] + random.uniform(-0.0001, 0.0001), 
                        office_coords[0] + random.uniform(-0.0001, 0.0001)
                    ]
                },
                "accuracy": random.uniform(5, 12),
                "speed": random.uniform(0, 0.3),
                "gps_TimeStamp": ts
            })

    return records

# Locations
HOME = [28.6139, 77.2090]   # Delhi
OFFICE = [28.5355, 77.3910] # Noida

data = generate_gps_sequence("user_999", HOME, OFFICE)

with open("training_data.json", "w") as f:
    json.dump(data, f, indent=2)

print(f"✅ Generated {len(data)} dummy GPS records in training_data.json")
