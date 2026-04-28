"""
GPS Mobility Intelligence System - Movement Classifier (Step 2)
Classifies GPS points into STAY / WALK / DRIVE based on speed.
"""

import logging
from typing import List, Dict, Any
from config import PipelineConfig

logger = logging.getLogger(__name__)


class MovementClassifier:
    """
    Classifies each GPS data point into movement categories
    based on speed thresholds.

    Rules:
        speed < 2 m/s   → STAY
        2 ≤ speed < 10   → WALK
        speed ≥ 10        → DRIVE
    """

    def __init__(self, config: PipelineConfig):
        self.stay_max = config.movement.stay_max_speed
        self.walk_max = config.movement.walk_max_speed

    def classify(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Classify all records by movement type.

        Args:
            records: Cleaned GPS records.

        Returns:
            Records with updated 'activity_type' field.
        """
        stats = {"STAY": 0, "WALK": 0, "DRIVE": 0, "UNKNOWN": 0}

        for record in records:
            speed = record.get("speed")
            if speed is None:
                record["activity_type"] = "UNKNOWN"
                stats["UNKNOWN"] += 1
                continue

            if speed < self.stay_max:
                record["activity_type"] = "STAY"
                stats["STAY"] += 1
            elif speed < self.walk_max:
                record["activity_type"] = "WALK"
                stats["WALK"] += 1
            else:
                record["activity_type"] = "DRIVE"
                stats["DRIVE"] += 1

        logger.info(f"Movement classification: {stats}")
        return records

    def classify_single(self, speed: float) -> str:
        """Classify a single speed value."""
        if speed < self.stay_max:
            return "STAY"
        elif speed < self.walk_max:
            return "WALK"
        return "DRIVE"
