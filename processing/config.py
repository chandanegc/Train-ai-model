"""
GPS Mobility Intelligence System - Configuration
Central configuration for all processing parameters.
"""

import os
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MongoConfig:
    """MongoDB connection settings."""
    uri: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017/gps_mobility")
    db_name: str = os.getenv("MONGODB_DB_NAME", "gps_mobility")
    collection_raw: str = "gps_data"
    collection_stay_points: str = "stay_points"
    collection_clusters: str = "location_clusters"
    collection_features: str = "cluster_features"
    batch_size: int = 10000


@dataclass
class CleaningConfig:
    """Data cleaning thresholds."""
    max_accuracy: float = 50.0  # Remove points with accuracy > 50m
    min_lat: float = -90.0
    max_lat: float = 90.0
    min_lng: float = -180.0
    max_lng: float = 180.0


@dataclass
class MovementConfig:
    """Movement classification thresholds (m/s)."""
    stay_max_speed: float = 2.0
    walk_max_speed: float = 10.0
    # speed >= walk_max_speed → DRIVE


@dataclass
class StayPointConfig:
    """Stay point detection parameters."""
    max_distance_meters: float = 100.0  # Points within 100m
    min_duration_seconds: float = 600.0  # At least 10 minutes


@dataclass
class ClusteringConfig:
    """DBSCAN clustering parameters."""
    eps_meters: float = 150.0  # 100 - 200 meter threshold
    min_samples: int = 2
    # Convert eps to approximate degrees for haversine
    # 1 degree ≈ 111,320 meters at equator
    @property
    def eps_degrees(self) -> float:
        return self.eps_meters / 111320.0


@dataclass
class LabelingConfig:
    """Place labeling time ranges."""
    night_start: int = 22  # 22:00
    night_end: int = 6  # 06:00
    office_start: int = 9  # 09:00
    office_end: int = 18  # 18:00
    weekdays: list = field(default_factory=lambda: [0, 1, 2, 3, 4])  # Mon-Fri


@dataclass
class MLConfig:
    """Machine learning parameters."""
    model_dir: str = os.path.join(os.path.dirname(__file__), "..", "ml", "models")
    place_classifier_path: str = "place_classifier.joblib"
    markov_model_path: str = "markov_transition.joblib"
    test_size: float = 0.2
    random_state: int = 42
    n_estimators: int = 100


@dataclass
class PipelineConfig:
    """Master configuration aggregating all sub-configs."""
    mongo: MongoConfig = field(default_factory=MongoConfig)
    cleaning: CleaningConfig = field(default_factory=CleaningConfig)
    movement: MovementConfig = field(default_factory=MovementConfig)
    stay_point: StayPointConfig = field(default_factory=StayPointConfig)
    clustering: ClusteringConfig = field(default_factory=ClusteringConfig)
    labeling: LabelingConfig = field(default_factory=LabelingConfig)
    ml: MLConfig = field(default_factory=MLConfig)


# Global config instance
config = PipelineConfig()
