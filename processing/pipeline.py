"""
GPS Mobility Intelligence System - Processing Pipeline Orchestrator
Runs the complete processing pipeline for a user's GPS data.
"""

import logging
import sys
import os
import json
from datetime import datetime
from typing import Optional, Dict, Any, List

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config, PipelineConfig
from data_cleaner import DataCleaner
from movement_classifier import MovementClassifier
from stay_detector import StayPointDetector
from location_clusterer import LocationClusterer
from place_labeler import PlaceLabeler
from feature_engineer import FeatureEngineer

# ─── Logging Setup ───
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-20s | %(levelname)-5s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("pipeline")


class GPSPipeline:
    """
    Orchestrates the full GPS data processing pipeline:

        Raw Data → Clean → Classify → Stay Points → Clusters
                 → Label → Features → (Store / ML)

    Supports:
        - Single user processing
        - Batch processing (all users)
        - MongoDB integration (optional, falls back to in-memory)
    """

    def __init__(self, pipeline_config: Optional[PipelineConfig] = None):
        cfg = pipeline_config or config

        self.cleaner = DataCleaner(cfg)
        self.classifier = MovementClassifier(cfg)
        self.stay_detector = StayPointDetector(cfg)
        self.clusterer = LocationClusterer(cfg)
        self.labeler = PlaceLabeler(cfg)
        self.feature_eng = FeatureEngineer(cfg)
        self.config = cfg

        self._mongo_client = None
        self._db = None

    # ─── MongoDB Connection ───

    def connect_mongo(self):
        """Connect to MongoDB (optional — pipeline works without it)."""
        try:
            from pymongo import MongoClient
            self._mongo_client = MongoClient(self.config.mongo.uri)
            self._db = self._mongo_client[self.config.mongo.db_name]
            logger.info(f"Connected to MongoDB: {self.config.mongo.db_name}")
        except Exception as e:
            logger.warning(f"MongoDB connection failed: {e}. Running in memory-only mode.")
            self._db = None

    def disconnect_mongo(self):
        """Close MongoDB connection."""
        if self._mongo_client:
            self._mongo_client.close()
            logger.info("MongoDB connection closed.")

    # ─── Core Pipeline ───

    def process_user(self, user_id: str, records: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """
        Run the full pipeline for a single user.

        Args:
            user_id: The user identifier.
            records: Optional list of GPS records. If None, fetches from MongoDB.

        Returns:
            Dict containing all pipeline outputs.
        """
        start_time = datetime.utcnow()
        logger.info(f"{'='*60}")
        logger.info(f"Processing user: {user_id}")
        logger.info(f"{'='*60}")

        # Step 0: Load data
        if records is None:
            records = self._fetch_from_mongo(user_id)

        if not records:
            logger.warning(f"No records found for user {user_id}")
            return {"user_id": user_id, "status": "no_data"}

        logger.info(f"Loaded {len(records)} raw records")

        # Step 1: Clean data
        cleaned = self.cleaner.clean(records)

        if not cleaned:
            logger.warning(f"All records removed during cleaning for user {user_id}")
            return {"user_id": user_id, "status": "all_filtered"}

        # Step 2: Classify movement
        classified = self.classifier.classify(cleaned)

        # Step 3: Detect stay points
        stay_points = self.stay_detector.detect(classified, user_id)

        if not stay_points:
            logger.warning(f"No stay points detected for user {user_id}")
            return {
                "user_id": user_id,
                "status": "no_stay_points",
                "total_records": len(records),
                "cleaned_records": len(cleaned),
            }

        # Step 4: Cluster locations
        clusters = self.clusterer.cluster(stay_points)

        if not clusters:
            logger.warning(f"No clusters found for user {user_id}")
            return {
                "user_id": user_id,
                "status": "no_clusters",
                "stay_points": len(stay_points),
            }

        # Step 5: Label places
        labeled_clusters = self.labeler.label(clusters)

        # Step 6: Generate features
        features = self.feature_eng.generate(labeled_clusters)

        # Store results
        if self._db:
            self._store_results(user_id, stay_points, labeled_clusters, features)

        # Build result
        elapsed = (datetime.utcnow() - start_time).total_seconds()

        result = {
            "user_id": user_id,
            "status": "success",
            "processing_time_seconds": round(elapsed, 2),
            "summary": {
                "total_raw_records": len(records),
                "cleaned_records": len(cleaned),
                "stay_points_detected": len(stay_points),
                "clusters_found": len(clusters),
                "labels": {
                    c.get("label", "OTHER"): c.get("cluster_id")
                    for c in labeled_clusters
                },
            },
            "stay_points": stay_points,
            "clusters": [
                {k: v for k, v in c.items() if k != "stay_points"}
                for c in labeled_clusters
            ],
            "features": features,
        }

        logger.info(f"Pipeline complete for {user_id} in {elapsed:.2f}s")
        logger.info(f"Summary: {json.dumps(result['summary'], indent=2)}")

        return result

    def process_all_users(self) -> List[Dict[str, Any]]:
        """
        Process all users with unprocessed data in MongoDB.

        Returns:
            List of per-user pipeline results.
        """
        if not self._db:
            logger.error("MongoDB not connected. Cannot process all users.")
            return []

        collection = self._db[self.config.mongo.collection_raw]
        user_ids = collection.distinct("user_id", {"processed": False})

        logger.info(f"Found {len(user_ids)} users with unprocessed data")

        results = []
        for i, uid in enumerate(user_ids):
            logger.info(f"Processing user {i+1}/{len(user_ids)}: {uid}")
            result = self.process_user(uid)
            results.append(result)

        return results

    # ─── MongoDB Helpers ───

    def _fetch_from_mongo(self, user_id: str) -> List[Dict]:
        """Fetch unprocessed GPS records for a user from MongoDB."""
        if not self._db:
            return []

        collection = self._db[self.config.mongo.collection_raw]
        cursor = collection.find(
            {"user_id": user_id, "processed": False}
        ).sort("gps_TimeStamp", 1).limit(self.config.mongo.batch_size)

        return list(cursor)

    def _store_results(
        self,
        user_id: str,
        stay_points: List[Dict],
        clusters: List[Dict],
        features: List[Dict]
    ):
        """Store pipeline results back into MongoDB."""
        try:
            # Store stay points
            if stay_points:
                sp_collection = self._db[self.config.mongo.collection_stay_points]
                sp_collection.delete_many({"user_id": user_id})  # Replace old
                sp_collection.insert_many(stay_points)

            # Store clusters (without nested stay_points to save space)
            if clusters:
                cl_collection = self._db[self.config.mongo.collection_clusters]
                cl_collection.delete_many({"user_id": user_id})
                clean_clusters = [
                    {**c, "user_id": user_id, "stay_points": None}
                    for c in clusters
                ]
                cl_collection.insert_many(clean_clusters)

            # Store features
            if features:
                ft_collection = self._db[self.config.mongo.collection_features]
                ft_collection.delete_many({"user_id": user_id})
                for f in features:
                    f["user_id"] = user_id
                ft_collection.insert_many(features)

            # Mark raw data as processed
            raw_collection = self._db[self.config.mongo.collection_raw]
            raw_collection.update_many(
                {"user_id": user_id, "processed": False},
                {"$set": {"processed": True}}
            )

            logger.info(f"Results stored in MongoDB for user {user_id}")

        except Exception as e:
            logger.error(f"Error storing results for {user_id}: {e}")


# ─── Standalone Demo Entry Point ───

def generate_demo_data(user_id: str = "demo_user_001") -> List[Dict]:
    """
    Generate synthetic GPS data for testing the pipeline.
    Simulates a user moving between home, office, and other locations.
    """
    import random
    import time

    random.seed(42)

    # Simulated locations
    home = {"lat": 28.6139, "lng": 77.2090}      # Delhi
    office = {"lat": 28.6280, "lng": 77.2197}     # ~2km from home
    mall = {"lat": 28.6353, "lng": 77.2250}        # ~3km from home

    data = []
    base_ts = int(time.time()) - 86400 * 7  # 7 days ago

    for day in range(7):
        day_ts = base_ts + day * 86400

        # Night at home (00:00–07:00)
        for h in range(0, 7):
            for m in range(0, 60, 10):
                ts = day_ts + h * 3600 + m * 60
                data.append({
                    "user_id": user_id,
                    "vin": "VIN001",
                    "location": {
                        "type": "Point",
                        "coordinates": [
                            home["lng"] + random.uniform(-0.0003, 0.0003),
                            home["lat"] + random.uniform(-0.0003, 0.0003),
                        ]
                    },
                    "accuracy": random.uniform(5, 30),
                    "speed": random.uniform(0, 0.5),
                    "gps_TimeStamp": ts,
                    "soc": random.uniform(50, 100),
                })

        # Commute to office (08:00–08:30)
        for m in range(0, 30, 5):
            ts = day_ts + 8 * 3600 + m * 60
            frac = m / 30
            lat = home["lat"] + frac * (office["lat"] - home["lat"])
            lng = home["lng"] + frac * (office["lng"] - home["lng"])
            data.append({
                "user_id": user_id,
                "vin": "VIN001",
                "location": {"type": "Point", "coordinates": [lng, lat]},
                "accuracy": random.uniform(5, 25),
                "speed": random.uniform(10, 30),
                "gps_TimeStamp": ts,
                "soc": random.uniform(40, 90),
            })

        # At office (09:00–17:00) - weekdays only
        if day < 5:
            for h in range(9, 17):
                for m in range(0, 60, 15):
                    ts = day_ts + h * 3600 + m * 60
                    data.append({
                        "user_id": user_id,
                        "vin": "VIN001",
                        "location": {
                            "type": "Point",
                            "coordinates": [
                                office["lng"] + random.uniform(-0.0002, 0.0002),
                                office["lat"] + random.uniform(-0.0002, 0.0002),
                            ]
                        },
                        "accuracy": random.uniform(5, 20),
                        "speed": random.uniform(0, 1),
                        "gps_TimeStamp": ts,
                        "soc": random.uniform(30, 80),
                    })

        # Evening at mall (weekends)
        if day >= 5:
            for h in range(14, 18):
                for m in range(0, 60, 15):
                    ts = day_ts + h * 3600 + m * 60
                    data.append({
                        "user_id": user_id,
                        "vin": "VIN001",
                        "location": {
                            "type": "Point",
                            "coordinates": [
                                mall["lng"] + random.uniform(-0.0003, 0.0003),
                                mall["lat"] + random.uniform(-0.0003, 0.0003),
                            ]
                        },
                        "accuracy": random.uniform(5, 25),
                        "speed": random.uniform(0, 1.5),
                        "gps_TimeStamp": ts,
                        "soc": random.uniform(20, 60),
                    })

        # Commute home (18:00–18:30)
        for m in range(0, 30, 5):
            ts = day_ts + 18 * 3600 + m * 60
            frac = m / 30
            start = office if day < 5 else mall
            lat = start["lat"] + frac * (home["lat"] - start["lat"])
            lng = start["lng"] + frac * (home["lng"] - start["lng"])
            data.append({
                "user_id": user_id,
                "vin": "VIN001",
                "location": {"type": "Point", "coordinates": [lng, lat]},
                "accuracy": random.uniform(5, 25),
                "speed": random.uniform(10, 25),
                "gps_TimeStamp": ts,
                "soc": random.uniform(20, 70),
            })

        # Evening at home (19:00–23:00)
        for h in range(19, 24):
            for m in range(0, 60, 15):
                ts = day_ts + h * 3600 + m * 60
                data.append({
                    "user_id": user_id,
                    "vin": "VIN001",
                    "location": {
                        "type": "Point",
                        "coordinates": [
                            home["lng"] + random.uniform(-0.0003, 0.0003),
                            home["lat"] + random.uniform(-0.0003, 0.0003),
                        ]
                    },
                    "accuracy": random.uniform(5, 30),
                    "speed": random.uniform(0, 0.8),
                    "gps_TimeStamp": ts,
                    "soc": random.uniform(30, 90),
                })

    return data


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="GPS Mobility Pipeline")
    parser.add_argument("--user-id", type=str, help="Process specific user")
    parser.add_argument("--all-users", action="store_true", help="Process all users")
    parser.add_argument("--demo", action="store_true", help="Run with demo data")
    parser.add_argument("--output", type=str, help="Output JSON file path")
    parser.add_argument("--no-mongo", action="store_true", help="Skip MongoDB connection")

    args = parser.parse_args()

    pipeline = GPSPipeline()

    if not args.no_mongo and not args.demo:
        pipeline.connect_mongo()

    try:
        if args.demo:
            logger.info("Running pipeline with synthetic demo data...")
            demo_data = generate_demo_data()
            result = pipeline.process_user("demo_user_001", records=demo_data)

            if args.output:
                # Remove non-serializable fields
                with open(args.output, "w") as f:
                    json.dump(result, f, indent=2, default=str)
                logger.info(f"Results written to {args.output}")
            else:
                print(json.dumps(result["summary"], indent=2))

        elif args.user_id:
            result = pipeline.process_user(args.user_id)
            print(json.dumps(result.get("summary", {}), indent=2))

        elif args.all_users:
            results = pipeline.process_all_users()
            logger.info(f"Processed {len(results)} users")

        else:
            parser.print_help()

    finally:
        pipeline.disconnect_mongo()
