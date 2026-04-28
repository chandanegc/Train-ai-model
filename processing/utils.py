"""
GPS Mobility Intelligence System - Utility Functions
Common geometric and temporal utilities used across the pipeline.
"""

import math
import hashlib
from datetime import datetime
from typing import Tuple, List, Dict, Any


# ─── Haversine Distance ───

def haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Calculate the great-circle distance between two points on Earth.
    
    Args:
        lat1, lng1: Coordinates of point 1 (degrees)
        lat2, lng2: Coordinates of point 2 (degrees)
    
    Returns:
        Distance in meters.
    """
    R = 6371000  # Earth's radius in meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (math.sin(d_phi / 2) ** 2 +
         math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


# ─── Centroid Calculation ───

def calculate_centroid(points: List[Dict[str, float]]) -> Tuple[float, float]:
    """
    Calculate the geographic centroid of a list of points.
    
    Args:
        points: List of dicts with 'lat' and 'lng' keys.
    
    Returns:
        Tuple of (center_lat, center_lng).
    """
    if not points:
        return (0.0, 0.0)
    
    avg_lat = sum(p["lat"] for p in points) / len(points)
    avg_lng = sum(p["lng"] for p in points) / len(points)
    return (avg_lat, avg_lng)


# ─── Timestamp Helpers ───

def timestamp_to_datetime(ts: float) -> datetime:
    """Convert a Unix timestamp (seconds or milliseconds) to datetime."""
    if ts > 1e12:
        ts = ts / 1000  # milliseconds → seconds
    return datetime.utcfromtimestamp(ts)


def get_hour(ts: float) -> int:
    """Extract hour (0–23) from Unix timestamp."""
    return timestamp_to_datetime(ts).hour


def get_day_of_week(ts: float) -> int:
    """Extract day of week (0=Monday, 6=Sunday) from Unix timestamp."""
    return timestamp_to_datetime(ts).weekday()


def is_weekend(ts: float) -> bool:
    """Check if timestamp falls on a weekend."""
    return get_day_of_week(ts) >= 5


def is_night(ts: float, night_start: int = 22, night_end: int = 6) -> bool:
    """Check if timestamp falls during night hours."""
    hour = get_hour(ts)
    return hour >= night_start or hour < night_end


def is_weekday_daytime(ts: float, office_start: int = 9, office_end: int = 18) -> bool:
    """Check if timestamp falls during weekday daytime."""
    hour = get_hour(ts)
    dow = get_day_of_week(ts)
    return dow < 5 and office_start <= hour < office_end


# ─── Privacy Helpers ───

def hash_user_id(user_id: str, salt: str = "gps_mobility_salt") -> str:
    """
    Hash a user_id for privacy compliance.
    Uses SHA-256 with a configurable salt.
    """
    return hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest()


# ─── Data Extraction ───

def extract_lat_lng(location: Dict) -> Tuple[float, float]:
    """
    Extract lat, lng from GeoJSON location object.
    GeoJSON stores coordinates as [lng, lat].
    
    Returns:
        Tuple of (lat, lng).
    """
    coords = location.get("coordinates", [0, 0])
    return (coords[1], coords[0])  # [lng, lat] → (lat, lng)
