"""
GPS Mobility Intelligence System - Bulk File Importer
Reads local CSV/JSON files and feeds them into the processing pipeline.
"""

import os
import sys
import json
import pandas as pd
import logging
from typing import List, Dict, Any

# Add processing directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import GPSPipeline
from config import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("bulk_importer")

def load_from_csv(file_path: str) -> List[Dict[str, Any]]:
    """Convert CSV data to Pipeline-friendly JSON format."""
    df = pd.read_csv(file_path)
    records = []
    
    for _, row in df.iterrows():
        record = {
            "user_id": str(row.get("user_id", "default_user")),
            "vin": str(row.get("vin", "UNKNOWN_VIN")),
            "location": {
                "type": "Point",
                "coordinates": [float(row["lng"]), float(row["lat"])]
            },
            "accuracy": float(row.get("accuracy", 10)),
            "speed": float(row.get("speed", 0)),
            "gps_TimeStamp": int(row["timestamp"]),
            "soc": float(row.get("soc", 100)),
            "heading": float(row.get("heading", 0)),
            "device_type": str(row.get("device_type", "bulk_file"))
        }
        records.append(record)
    
    return records

def load_from_json(file_path: str) -> List[Dict[str, Any]]:
    """Load records from a JSON file."""
    with open(file_path, "r") as f:
        data = json.load(f)
        # If it's a list, return it. If it's a dict with a data key, return that.
        if isinstance(data, list):
            return data
        return data.get("data", [])

def run_import(file_path: str, specific_user_id: str = None):
    """Main entry point for importing and processing a file."""
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        return

    logger.info(f"Loading file: {file_path}")
    
    if file_path.endswith(".csv"):
        all_records = load_from_csv(file_path)
    elif file_path.endswith(".json"):
        all_records = load_from_json(file_path)
    else:
        logger.error("Unsupported file format. Use .csv or .json")
        return

    if not all_records:
        logger.warning("No records found in file.")
        return

    # Get unique user IDs
    user_ids = {specific_user_id} if specific_user_id else {r.get("user_id") for r in all_records}
    logger.info(f"Detected {len(user_ids)} unique users in file.")

    pipeline = GPSPipeline()
    batch_summary = []

    for user_id in sorted(list(user_ids)):
        if not user_id: continue
        
        user_records = [r for r in all_records if r.get("user_id") == user_id]
        logger.info(f"Processing {len(user_records)} records for user: {user_id}")

        result = pipeline.process_user(user_id, records=user_records)
        
        summary = {
            "user_id": user_id,
            "status": result.get("status"),
            "records": len(user_records),
            "clusters": len(result.get("clusters", []))
        }
        batch_summary.append(summary)

    # Print final summary table
    print("\n" + "="*50)
    print(f"{'USER_ID':<15} | {'STATUS':<15} | {'CLUSTERS':<10}")
    print("-" * 50)
    for s in batch_summary:
        print(f"{s['user_id']:<15} | {s['status']:<15} | {s['clusters']:<10}")
    print("="*50 + "\n")

    return batch_summary

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python bulk_import.py <path_to_file> [user_id]")
    else:
        path = sys.argv[1]
        uid = sys.argv[2] if len(sys.argv) > 2 else None
        run_import(path, uid)
