"""
GPS Mobility Intelligence System - Place Labeler (Step 5)
Automatically labels clusters as HOME, OFFICE, or OTHER.
"""

import logging
from typing import List, Dict, Any
from config import PipelineConfig

logger = logging.getLogger(__name__)


class PlaceLabeler:
    """
    Assigns semantic labels to location clusters based on visit patterns.

    Rules:
        HOME   → Cluster with maximum visits during night (22:00–06:00)
        OFFICE → Cluster with maximum visits during weekday daytime (09:00–18:00)
        OTHER  → Everything else

    For a single user, there is typically one HOME and one OFFICE.
    All other clusters are labeled OTHER.
    """

    def __init__(self, config: PipelineConfig):
        self.night_start = config.labeling.night_start
        self.night_end = config.labeling.night_end
        self.office_start = config.labeling.office_start
        self.office_end = config.labeling.office_end
        self.weekdays = config.labeling.weekdays

    def label(self, clusters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Label clusters for a single user.

        Args:
            clusters: List of cluster dicts from LocationClusterer.

        Returns:
            Clusters with added 'label' field.
        """
        if not clusters:
            return clusters

        # Calculate night and office scores for each cluster
        for cluster in clusters:
            hours = cluster.get("visit_hours", [])
            days = cluster.get("visit_days", [])
            visits = cluster.get("total_visits", 0)

            night_count = self._count_night_visits(hours)
            office_count = self._count_office_visits(hours, days)

            cluster["night_visit_count"] = night_count
            cluster["day_visit_count"] = visits - night_count
            cluster["office_visit_count"] = office_count
            cluster["night_ratio"] = night_count / visits if visits > 0 else 0
            cluster["office_ratio"] = office_count / visits if visits > 0 else 0

        # Find the best HOME candidate (max night visits)
        home_cluster = max(clusters, key=lambda c: c["night_visit_count"])

        # Find the best OFFICE candidate (max weekday daytime visits)
        # Must be different from home
        office_candidates = [c for c in clusters if c["cluster_id"] != home_cluster["cluster_id"]]
        office_cluster = (
            max(office_candidates, key=lambda c: c["office_visit_count"])
            if office_candidates
            else None
        )

        # Assign labels
        for cluster in clusters:
            if cluster["cluster_id"] == home_cluster["cluster_id"]:
                # Only label as HOME if there are meaningful night visits
                if cluster["night_visit_count"] >= 2:
                    cluster["label"] = "HOME"
                else:
                    cluster["label"] = "OTHER"
            elif (
                office_cluster
                and cluster["cluster_id"] == office_cluster["cluster_id"]
                and cluster["office_visit_count"] >= 2
            ):
                cluster["label"] = "OFFICE"
            else:
                cluster["label"] = "OTHER"

        # Log results
        labels = {c["cluster_id"]: c["label"] for c in clusters}
        logger.info(f"Place labeling complete: {labels}")

        return clusters

    def _count_night_visits(self, hours: List[int]) -> int:
        """Count visits during night hours (22:00–06:00)."""
        return sum(
            1 for h in hours
            if h >= self.night_start or h < self.night_end
        )

    def _count_office_visits(self, hours: List[int], days: List[int]) -> int:
        """Count visits during weekday daytime (09:00–18:00, Mon–Fri)."""
        return sum(
            1 for h, d in zip(hours, days)
            if d in self.weekdays and self.office_start <= h < self.office_end
        )

    def label_single_point(self, hour: int, day_of_week: int) -> str:
        """
        Label a single time point (used during ML training).

        Returns:
            'home', 'office', or 'other'
        """
        is_night = hour >= self.night_start or hour < self.night_end
        is_office_time = (
            day_of_week in self.weekdays
            and self.office_start <= hour < self.office_end
        )

        if is_night:
            return "home"
        elif is_office_time:
            return "office"
        return "other"
