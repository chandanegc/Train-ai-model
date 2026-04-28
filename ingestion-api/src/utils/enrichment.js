/**
 * Enrichment Utilities
 * Auto-populates mandatory additional fields before storage.
 */

const DAYS_OF_WEEK = [
  "Sunday",
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
];

/**
 * Determine time-of-day category from hour.
 * @param {number} hour - 0-23
 * @returns {string} morning | afternoon | evening | night
 */
function getTimeOfDay(hour) {
  if (hour >= 6 && hour < 12) return "morning";
  if (hour >= 12 && hour < 17) return "afternoon";
  if (hour >= 17 && hour < 22) return "evening";
  return "night";
}

/**
 * Enrich a single GPS data point with derived fields.
 * Mutates the object in-place and returns it.
 * @param {Object} point - Raw GPS data point
 * @returns {Object} Enriched GPS data point
 */
function enrichGpsPoint(point) {
  const timestamp = point.gps_TimeStamp;
  const date = new Date(
    typeof timestamp === "number" && timestamp < 1e12
      ? timestamp * 1000 // seconds → ms
      : timestamp
  );

  // Day of week
  point.day_of_week = DAYS_OF_WEEK[date.getUTCDay()];

  // Is weekend
  const dayIndex = date.getUTCDay();
  point.is_weekend = dayIndex === 0 || dayIndex === 6;

  // Time of day
  point.time_of_day = getTimeOfDay(date.getUTCHours());

  // Default device_type if missing
  if (!point.device_type) {
    point.device_type = "unknown";
  }

  // Default heading if missing
  if (point.heading === undefined || point.heading === null) {
    point.heading = 0;
  }

  // Auto-classify activity type based on speed
  if (point.speed !== undefined && point.speed !== null) {
    if (point.speed < 2) {
      point.activity_type = "STAY";
    } else if (point.speed < 10) {
      point.activity_type = "WALK";
    } else {
      point.activity_type = "DRIVE";
    }
  }

  // Ensure timestamps
  const now = Date.now();
  if (!point.createdOn) point.createdOn = now;
  if (!point.updatedOn) point.updatedOn = now;

  return point;
}

/**
 * Enrich an array of GPS data points.
 * @param {Object[]} points - Array of raw GPS data points
 * @returns {Object[]} Array of enriched points
 */
function enrichBatch(points) {
  return points.map(enrichGpsPoint);
}

module.exports = { enrichGpsPoint, enrichBatch, getTimeOfDay };
