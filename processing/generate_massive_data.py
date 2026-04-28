import json
import random
import time
import os

def generate_gps_sequence(user_id, home_coords, office_coords, days=30):
    records = []
    # Start from 30 days ago
    start_ts = int(time.time() * 1000) - (days * 86400 * 1000)
    
    for day in range(days):
        base_ts = start_ts + (day * 86400 * 1000)
        is_weekend = (day % 7) >= 5 # Simulating weekends
        
        # 💤 Night at Home (00:00 to 08:00)
        for i in range(0, 48): 
            ts = base_ts + (i * 10 * 60 * 1000)
            records.append({
                "user_id": user_id,
                "vin": f"VIN_{user_id}",
                "location": {
                    "type": "Point",
                    "coordinates": [
                        home_coords[1] + random.uniform(-0.0002, 0.0002), 
                        home_coords[0] + random.uniform(-0.0002, 0.0002)
                    ]
                },
                "accuracy": random.uniform(5, 20),
                "speed": random.uniform(0, 0.5),
                "gps_TimeStamp": ts
            })

        if not is_weekend:
            # 🚗 Commute to Office (08:00 to 09:00)
            commute_start = base_ts + (48 * 10 * 60 * 1000)
            for i in range(0, 6): 
                ts = commute_start + (i * 10 * 60 * 1000)
                frac = i / 6
                lat = home_coords[0] + frac * (office_coords[0] - home_coords[0])
                lng = home_coords[1] + frac * (office_coords[1] - home_coords[1])
                records.append({
                    "user_id": user_id,
                    "vin": f"VIN_{user_id}",
                    "location": {"type": "Point", "coordinates": [lng, lat]},
                    "accuracy": random.uniform(10, 40),
                    "speed": random.uniform(20, 50),
                    "gps_TimeStamp": ts
                })

            # 💼 At Office (09:00 to 18:00)
            office_start = commute_start + (6 * 10 * 60 * 1000)
            for i in range(0, 54): 
                ts = office_start + (i * 10 * 60 * 1000)
                records.append({
                    "user_id": user_id,
                    "vin": f"VIN_{user_id}",
                    "location": {
                        "type": "Point",
                        "coordinates": [
                            office_coords[1] + random.uniform(-0.0002, 0.0002), 
                            office_coords[0] + random.uniform(-0.0002, 0.0002)
                        ]
                    },
                    "accuracy": random.uniform(5, 15),
                    "speed": random.uniform(0, 0.6),
                    "gps_TimeStamp": ts
                })
        else:
            # 🏖️ Weekend Logic: Stay at home or random trip
            trip_coords = [home_coords[0] + 0.05, home_coords[1] + 0.05]
            for i in range(48, 144): # Full day
                ts = base_ts + (i * 10 * 60 * 1000)
                # 80% chance at home, 20% at random place
                loc = home_coords if random.random() > 0.2 else trip_coords
                records.append({
                    "user_id": user_id,
                    "vin": f"VIN_{user_id}",
                    "location": {
                        "type": "Point",
                        "coordinates": [
                            loc[1] + random.uniform(-0.0005, 0.0005), 
                            loc[0] + random.uniform(-0.0005, 0.0005)
                        ]
                    },
                    "accuracy": random.uniform(5, 30),
                    "speed": random.uniform(0, 2),
                    "gps_TimeStamp": ts
                })

    return records

# Generate for 10 Users
all_data = []
for u in range(1, 11):
    uid = f"user_{u:03d}"
    # Randomly vary Home/Office locations slightly for each user
    h = [28.6 + random.uniform(-0.1, 0.1), 77.2 + random.uniform(-0.1, 0.1)]
    o = [28.5 + random.uniform(-0.1, 0.1), 77.4 + random.uniform(-0.1, 0.1)]
    
    print(f"Generating data for {uid}...")
    all_data.extend(generate_gps_sequence(uid, h, o, days=30))

with open("massive_training_data.json", "w") as f:
    json.dump(all_data, f, indent=2)

print(f"\n✅ Total Records Generated: {len(all_data)}")
print("File Saved: massive_training_data.json")
