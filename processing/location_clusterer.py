"""
GPS Mobility Intelligence System - Location Clusterer (Step 4)
Clusters stay points into meaningful locations using DBSCAN.
"""

import logging
import numpy as np
from typing import List, Dict, Any
from sklearn.cluster import DBSCAN
from config import PipelineConfig

logger = logging.getLogger(__name__)


class LocationClusterer:
    """
    Clusters stay points into meaningful places using DBSCAN.

    DBSCAN is ideal because:
    - No need to predefine number of clusters
    - Handles noise (outlier stay points)
    - Works well with geographic distance

    Uses haversine metric for accurate earth-surface distances.
    """

    def __init__(self, config: PipelineConfig):
        self.eps = config.clustering.eps_meters
        self.min_samples = config.clustering.min_samples

    def cluster(self, stay_points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Cluster stay points using DBSCAN with haversine distance.

        Args:
            stay_points: List of stay point dicts with 'lat' and 'lng'.

        Returns:
            List of cluster dicts with center, visits, durations, etc.
        """
        if len(stay_points) < self.min_samples:
            logger.warning(
                f"Too few stay points ({len(stay_points)}) for clustering. "
                f"Minimum required: {self.min_samples}"
            )
            return []

        # Prepare coordinate matrix [lat, lng] in radians for haversine
        coords = np.array([
            [sp["lat"], sp["lng"]] for sp in stay_points
        ])
        coords_rad = np.radians(coords)

        # DBSCAN with haversine metric
        # eps must be in radians: meters / Earth's radius
        eps_rad = self.eps / 6371000.0

        db = DBSCAN(
            eps=eps_rad,
            min_samples=self.min_samples,
            metric="haversine",
            algorithm="ball_tree",
        )
        labels = db.fit_predict(coords_rad)

        # Assign labels back to stay points
        for i, sp in enumerate(stay_points):
            sp["cluster_id"] = int(labels[i])

        # Aggregate clusters (ignoring noise label -1)
        clusters = self._aggregate_clusters(stay_points, labels)

        noise_count = int(np.sum(labels == -1))
        logger.info(
            f"DBSCAN clustering: {len(clusters)} clusters found, "
            f"{noise_count} noise points"
        )

        return clusters

    def _aggregate_clusters(
        self,
        stay_points: List[Dict],
        labels: np.ndarray
    ) -> List[Dict[str, Any]]:
        """
        Aggregate stay points by cluster label into cluster summaries.
        """
        unique_labels = set(labels)
        clusters = []

        for label in sorted(unique_labels):
            if label == -1:
                continue  # Skip noise

            cluster_points = [
                sp for sp, l in zip(stay_points, labels) if l == label
            ]

            if not cluster_points:
                continue

            # Compute cluster center
            center_lat = np.mean([p["lat"] for p in cluster_points])
            center_lng = np.mean([p["lng"] for p in cluster_points])

            # Compute statistics
            durations = [p.get("duration", 0) for p in cluster_points]
            hours = [p.get("start_hour", 12) for p in cluster_points]
            days = [p.get("day_of_week", 0) for p in cluster_points]

            cluster = {
                "cluster_id": int(label),
                "center_lat": round(float(center_lat), 6),
                "center_lng": round(float(center_lng), 6),
                "total_visits": len(cluster_points),
                "avg_duration": round(float(np.mean(durations)), 1),
                "total_duration": round(float(np.sum(durations)), 1),
                "min_duration": round(float(np.min(durations)), 1),
                "max_duration": round(float(np.max(durations)), 1),
                "stay_points": cluster_points,
                "visit_hours": hours,
                "visit_days": days,
            }

            clusters.append(cluster)

        return clusters
