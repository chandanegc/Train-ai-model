# 🧪 Custom Data se Kaise Test Karein?

Agar aapke paas apna GPS data hai, to aap use in steps se check kar sakte hain.

---

## 1. Apna Data Taiyar Karein (Format)

### Option A: CSV Format (Sabse Asan)
Ek `my_data.csv` file banayein is header ke sath:
`user_id, vin, lat, lng, timestamp, speed, accuracy`

**Example:**
```csv
user_id,vin,lat,lng,timestamp,speed,accuracy
my_user_001,VIN_XYZ,28.6139,77.2090,1714330800000,0.2,10
my_user_001,VIN_XYZ,28.6140,77.2091,1714331400000,0.1,8
```
*(Tip: Timestamp miliseconds mein honi chahiye, jaise `1714330800000`)*

### Option B: JSON Format
`my_data.json` file ka format aisa hona chahiye:
```json
[
  {
    "user_id": "my_user_001",
    "vin": "VIN_XYZ",
    "location": { "type": "Point", "coordinates": [77.2090, 28.6139] },
    "speed": 0.2,
    "accuracy": 10,
    "gps_TimeStamp": 1714330800000
  }
]
```

---

## 2. Data ko System mein Import Karein

Apni file ko `processing/` folder mein rakhein aur yeh command chalayein:

```powershell
cd processing
python bulk_import.py "my_data.csv"
```
*Ya agar JSON hai:*
```powershell
python bulk_import.py "my_data.json"
```

---

## 3. Output Kaise Check Karein?

Jab import command khatam hogi, to `processing/` folder mein ek nayi file banegi:
**`processed_my_user_001.json`**

Is file ko open karke aap dekh sakte hain:
- **Stay Points**: User kahan-kahan ruka.
- **Clusters**: AI ne kahan "Home" aur kahan "Office" detect kiya.

---

## 4. Custom Data par Machine Learning Kaise Karein?

Agar aap chahte hain ki AI aapke data se seekhe, to import ke baad yeh karein:

```powershell
# Model ko dubara train karein (Aapka naya data ab machine seekh legi)
python ml/train_place_classifier.py
python ml/train_next_location.py
```

---

## 5. Prediction API se Check Karein

Pura process hone ke baad, aap Prediction API se result maang sakte hain:

**Endpoint:** `POST http://localhost:5000/api/predict-location`
**Body:**
```json
{
  "current_location": "HOME", 
  "time_of_day": "morning"
}
```
*Yahan API wahi Answer degi jo usne aapke `my_data.csv` se seekha hai.*

---

## 💡 Pro Tips:
1. **At least 2-3 din ka data** dalein taaki AI pattern pehchan sake.
2. **Precision**: Lat/Lng ke 4-5 decimal places (e.g. 28.6139) zaroori hain accuracy ke liye.
3. **Speed**: Agar stay point detect nahi ho raha, to check karein ki data mein `speed < 2` hai ya nahi.
