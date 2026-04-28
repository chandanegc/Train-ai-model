"""
GPS Mobility Intelligence System - Feature Engineer (Step 6)
Generates ML-ready features from labeled clusters.
"""

import logging
import numpy as np
from typing import List, Dict, Any
from config import PipelineConfig

logger = logging.getLogger(__name__)


class FeatureEngineer:
    """
    Generates feature vectors for each cluster, used for:
    - Place classification (ML Model 1)
    - Behavioral analysis
    - Anomaly detection

    Features per cluster:
        visit_count       - Total number of visits
        avg_duration      - Average stay duration (seconds)
        night_visit_count - Visits during 22:00–06:00
        day_visit_count   - Visits outside night hours
        weekday_ratio     - Proportion of visits on weekdays
        weekend_ratio     - Proportion of visits on weekends
    """

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.weekdays = set(config.labeling.weekdays)

    def generate(self, clusters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate feature vectors for all clusters.

        Args:
            clusters: Labeled cluster dicts from PlaceLabeler.

        Returns:
            List of feature dicts, one per cluster.
        """
        features_list = []

        for cluster in clusters:
            features = self._extract_features(cluster)
            features_list.append(features)

        logger.info(f"Generated features for {len(features_list)} clusters")
        return features_list

    def _extract_features(self, cluster: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract feature vector from a single cluster.
        """
        visit_hours = cluster.get("visit_hours", [])
        visit_days = cluster.get("visit_days", [])
        stay_points = cluster.get("stay_points", [])
        total_visits = cluster.get("total_visits", len(stay_points))

        # Night vs day visits
        night_count = cluster.get("night_visit_count", 0)
        day_count = cluster.get("day_visit_count", total_visits - night_count)

        # Weekday / weekend ratio
        weekday_visits = sum(1 for d in visit_days if d in self.weekdays)
        weekend_visits = total_visits - weekday_visits

        weekday_ratio = weekday_visits / total_visits if total_visits > 0 else 0
        weekend_ratio = weekend_visits / total_visits if total_visits > 0 else 0

        # Duration statistics
        durations = [sp.get("duration", 0) for sp in stay_points]
        avg_duration = float(np.mean(durations)) if durations else 0
        std_duration = float(np.std(durations)) if len(durations) > 1 else 0

        # Hour distribution
        hour_entropy = self._hour_entropy(visit_hours)

        # Peak hour
        peak_hour = self._peak_hour(visit_hours)

        features = {
            # Cluster identity
            "cluster_id": cluster.get("cluster_id"),
            "center_lat": cluster.get("center_lat"),
            "center_lng": cluster.get("center_lng"),
            "label": cluster.get("label", "OTHER"),

            # Core features (required by spec)
            "visit_count": total_visits,
            "avg_duration": round(avg_duration, 1),
            "night_visit_count": night_count,
            "day_visit_count": day_count,
            "weekday_ratio": round(weekday_ratio, 4),
            "weekend_ratio": round(weekend_ratio, 4),

            # Extended features (for ML)
            "total_duration": cluster.get("total_duration", sum(durations)),
            "std_duration": round(std_duration, 1),
            "min_duration": cluster.get("min_duration", min(durations) if durations else 0),
            "max_duration": cluster.get("max_duration", max(durations) if durations else 0),
            "hour_entropy": round(hour_entropy, 4),
            "peak_hour": peak_hour,
            "night_ratio": round(night_count / total_visits, 4) if total_visits > 0 else 0,
            "office_ratio": cluster.get("office_ratio", 0),
        }

        return features

    def _hour_entropy(self, hours: List[int]) -> float:
        """
        Calculate Shannon entropy of visit hour distribution.
        High entropy → visits spread across many hours (e.g., shopping mall).
        Low entropy → visits concentrated in few hours (e.g., home at night).
        """
        if not hours:
            return 0.0

        counts = np.zeros(24)
        for h in hours:
            counts[h] += 1
        probs = counts / counts.sum()
        probs = probs[probs > 0]

        return float(-np.sum(probs * np.log2(probs)))

    def _peak_hour(self, hours: List[int]) -> int:
        """Find the most common visit hour."""
        if not hours:
            return 12

        counts = np.zeros(24)
        for h in hours:
            counts[h] += 1
        return int(np.argmax(counts))

    def to_ml_vectors(self, features_list: List[Dict]) -> tuple:
        """
        Convert feature dicts into numpy arrays for ML training.

        Returns:
            (X, y, feature_names) where:
                X: numpy array of shape (n_samples, n_features)
                y: numpy array of labels
                feature_names: list of feature column names
        """
        feature_cols = [
            "center_lat", "center_lng",
            "visit_count", "avg_duration",
            "night_visit_count", "day_visit_count",
            "weekday_ratio", "weekend_ratio",
            "std_duration", "hour_entropy",
            "peak_hour", "night_ratio",
        ]

        X = np.array([
            [f.get(col, 0) for col in feature_cols]
            for f in features_list
        ])

        label_map = {"HOME": 0, "OFFICE": 1, "OTHER": 2,
                      "home": 0, "office": 1, "other": 2}
        y = np.array([
            label_map.get(f.get("label", "OTHER"), 2)
            for f in features_list
        ])

        return X, y, feature_cols
