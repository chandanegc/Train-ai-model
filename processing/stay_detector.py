"""
GPS Mobility Intelligence System - Stay Point Detector (Step 3)
Groups GPS points into stay points based on distance and duration.
"""

import logging
from typing import List, Dict, Any, Optional
from utils import haversine_distance, extract_lat_lng, timestamp_to_datetime
from config import PipelineConfig

logger = logging.getLogger(__name__)


class StayPointDetector:
    """
    Detects stay points from a sequence of GPS records.

    A stay point is formed when:
    - All points are within max_distance_meters of each other
    - The total duration spans at least min_duration_seconds

    Algorithm:
        1. Start with point i as anchor
        2. Expand window forward while distance from anchor < threshold
        3. If duration of window ≥ min_duration → emit stay point
        4. Move anchor past the window and repeat
    """

    def __init__(self, config: PipelineConfig):
        self.max_distance = config.stay_point.max_distance_meters
        self.min_duration = config.stay_point.min_duration_seconds

    def detect(self, records: List[Dict[str, Any]], user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Detect stay points from sorted GPS records.

        Args:
            records: GPS records sorted by gps_TimeStamp (ascending).
            user_id: Optional user_id override (otherwise taken from first record).

        Returns:
            List of stay point dicts.
        """
        if not records:
            return []

        if user_id is None:
            user_id = records[0].get("user_id", "unknown")

        # Filter to STAY-classified points only for more accurate detection
        stay_records = [r for r in records if r.get("activity_type") == "STAY"]

        if len(stay_records) < 2:
            logger.info(f"User {user_id}: Not enough STAY points ({len(stay_records)})")
            return []

        stay_points = []
        i = 0
        n = len(stay_records)

        while i < n:
            anchor = stay_records[i]
            anchor_lat, anchor_lng = extract_lat_lng(anchor["location"])
            anchor_ts = anchor["gps_TimeStamp"]

            j = i + 1

            # Expand window while within distance threshold
            while j < n:
                point = stay_records[j]
                point_lat, point_lng = extract_lat_lng(point["location"])

                dist = haversine_distance(anchor_lat, anchor_lng, point_lat, point_lng)

                if dist > self.max_distance:
                    break
                j += 1

            # Check if window meets minimum duration requirement
            last_idx = j - 1
            if last_idx > i:
                last_ts = stay_records[last_idx]["gps_TimeStamp"]
                duration = self._compute_duration(anchor_ts, last_ts)

                if duration >= self.min_duration:
                    # Collect all points in this stay
                    window_points = stay_records[i:j]
                    stay_point = self._create_stay_point(
                        user_id, window_points, duration
                    )
                    stay_points.append(stay_point)

                    # Skip past the stay window
                    i = j
                    continue

            i += 1

        logger.info(f"User {user_id}: Detected {len(stay_points)} stay points")
        return stay_points

    def _compute_duration(self, start_ts: float, end_ts: float) -> float:
        """Compute duration in seconds, handling both seconds and milliseconds."""
        if start_ts > 1e12:
            start_ts /= 1000
        if end_ts > 1e12:
            end_ts /= 1000
        return abs(end_ts - start_ts)

    def _create_stay_point(
        self,
        user_id: str,
        points: List[Dict],
        duration: float
    ) -> Dict[str, Any]:
        """
        Create a stay point from a group of GPS records.

        Computes the centroid of all points in the group.
        """
        lats = []
        lngs = []
        timestamps = []

        for p in points:
            lat, lng = extract_lat_lng(p["location"])
            lats.append(lat)
            lngs.append(lng)
            timestamps.append(p["gps_TimeStamp"])

        center_lat = sum(lats) / len(lats)
        center_lng = sum(lngs) / len(lngs)
        start_time = min(timestamps)
        end_time = max(timestamps)

        # Normalize timestamps
        if start_time > 1e12:
            start_time /= 1000
        if end_time > 1e12:
            end_time /= 1000

        return {
            "user_id": user_id,
            "lat": round(center_lat, 6),
            "lng": round(center_lng, 6),
            "start_time": start_time,
            "end_time": end_time,
            "duration": round(duration, 1),
            "num_points": len(points),
            "start_hour": timestamp_to_datetime(start_time).hour,
            "day_of_week": timestamp_to_datetime(start_time).weekday(),
        }
