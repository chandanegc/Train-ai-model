"""
GPS Mobility Intelligence System - Data Cleaner (Step 1)
Removes noisy, duplicate, and invalid GPS records.
"""

import logging
from typing import List, Dict, Any
from config import PipelineConfig

logger = logging.getLogger(__name__)


class DataCleaner:
    """
    Cleans raw GPS data by removing:
    - Points with accuracy > threshold
    - Duplicate timestamps for the same user
    - Invalid coordinates (out of range)
    """

    def __init__(self, config: PipelineConfig):
        self.config = config.cleaning

    def clean(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Run all cleaning steps on a list of GPS records.

        Args:
            records: List of raw GPS data dicts from MongoDB.

        Returns:
            Cleaned list of GPS records.
        """
        initial_count = len(records)
        logger.info(f"Starting data cleaning: {initial_count} records")

        # Step 1: Remove invalid coordinates
        records = self._remove_invalid_coords(records)
        logger.info(f"After coordinate filter: {len(records)} records")

        # Step 2: Remove low-accuracy points
        records = self._remove_low_accuracy(records)
        logger.info(f"After accuracy filter: {len(records)} records")

        # Step 3: Remove duplicate timestamps per user
        records = self._remove_duplicate_timestamps(records)
        logger.info(f"After dedup: {len(records)} records")

        # Step 4: Sort by timestamp
        records.sort(key=lambda r: r.get("gps_TimeStamp", 0))

        removed = initial_count - len(records)
        logger.info(
            f"Cleaning complete: {len(records)} kept, {removed} removed "
            f"({removed / initial_count * 100:.1f}% removed)"
        )

        return records

    def _remove_invalid_coords(self, records: List[Dict]) -> List[Dict]:
        """Remove records with out-of-range or missing coordinates."""
        valid = []
        for r in records:
            loc = r.get("location", {})
            coords = loc.get("coordinates")
            if not coords or len(coords) != 2:
                continue
            lng, lat = coords
            if (self.config.min_lng <= lng <= self.config.max_lng and
                    self.config.min_lat <= lat <= self.config.max_lat):
                valid.append(r)
        return valid

    def _remove_low_accuracy(self, records: List[Dict]) -> List[Dict]:
        """Remove records where GPS accuracy exceeds threshold."""
        return [
            r for r in records
            if r.get("accuracy", float("inf")) <= self.config.max_accuracy
        ]

    def _remove_duplicate_timestamps(self, records: List[Dict]) -> List[Dict]:
        """Remove duplicate timestamps per user, keeping the first occurrence."""
        seen = set()
        unique = []
        for r in records:
            key = (r.get("user_id"), r.get("gps_TimeStamp"))
            if key not in seen:
                seen.add(key)
                unique.append(r)
        return unique
