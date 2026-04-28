const express = require("express");
const mongoose = require("mongoose");
const router = express.Router();
const GpsData = require("../models/GpsData");
const { validateSingleGps, validateBatchGps } = require("../middleware/validator");
const { enrichGpsPoint, enrichBatch } = require("../utils/enrichment");
const logger = require("../utils/logger");

/**
 * Middleware: check if MongoDB is connected before processing DB requests.
 */
function requireDB(req, res, next) {
  if (mongoose.connection.readyState !== 1) {
    return res.status(503).json({
      success: false,
      error: "Database not connected",
      message: "MongoDB is not available. Start MongoDB locally or set MONGODB_URI in .env to a MongoDB Atlas URI.",
      help: "Run: mongod --dbpath /data/db  OR  use MongoDB Atlas free tier",
    });
  }
  next();
}

/**
 * POST /api/gps/ingest
 * Ingest a single GPS data point.
 */
router.post("/ingest", requireDB, validateSingleGps, async (req, res) => {
  try {
    const enrichedPoint = enrichGpsPoint(req.body);
    const gpsRecord = new GpsData(enrichedPoint);
    await gpsRecord.save();

    logger.info(`GPS point ingested for user: ${gpsRecord.user_id}`);

    res.status(201).json({
      success: true,
      message: "GPS data ingested successfully",
      data: {
        id: gpsRecord._id,
        user_id: gpsRecord.user_id,
        activity_type: gpsRecord.activity_type,
        timestamp: gpsRecord.gps_TimeStamp,
      },
    });
  } catch (error) {
    logger.error("Single ingest error:", error);

    if (error.code === 11000) {
      return res.status(409).json({
        success: false,
        error: "Duplicate data point",
      });
    }

    res.status(500).json({
      success: false,
      error: "Internal server error",
    });
  }
});

/**
 * POST /api/gps/ingest/batch
 * Ingest multiple GPS data points (up to 10,000 per request).
 */
router.post("/ingest/batch", requireDB, validateBatchGps, async (req, res) => {
  try {
    const { data } = req.body;
    const enrichedData = enrichBatch(data);
    const results = await GpsData.bulkInsertGPS(enrichedData);

    logger.info(
      `Batch ingest: ${results.length} points for ${new Set(data.map((d) => d.user_id)).size} users`
    );

    res.status(201).json({
      success: true,
      message: `${results.length} GPS data points ingested successfully`,
      data: {
        inserted_count: results.length,
        total_submitted: data.length,
      },
    });
  } catch (error) {
    logger.error("Batch ingest error:", error);

    // insertMany with ordered:false throws BulkWriteError
    if (error.name === "MongoBulkWriteError") {
      const inserted = error.insertedDocs?.length || 0;
      return res.status(207).json({
        success: true,
        message: "Partial batch insert completed",
        data: {
          inserted_count: inserted,
          total_submitted: req.body.data.length,
          errors: error.writeErrors?.length || 0,
        },
      });
    }

    res.status(500).json({
      success: false,
      error: "Internal server error",
    });
  }
});

/**
 * GET /api/gps/user/:userId
 * Get GPS data for a specific user with pagination.
 */
router.get("/user/:userId", requireDB, async (req, res) => {
  try {
    const { userId } = req.params;
    const {
      page = 1,
      limit = 100,
      start_time,
      end_time,
      activity_type,
    } = req.query;

    const query = { user_id: userId };

    if (start_time || end_time) {
      query.gps_TimeStamp = {};
      if (start_time) query.gps_TimeStamp.$gte = Number(start_time);
      if (end_time) query.gps_TimeStamp.$lte = Number(end_time);
    }

    if (activity_type) {
      query.activity_type = activity_type.toUpperCase();
    }

    const skip = (Number(page) - 1) * Number(limit);

    const [data, total] = await Promise.all([
      GpsData.find(query)
        .sort({ gps_TimeStamp: -1 })
        .skip(skip)
        .limit(Number(limit))
        .lean(),
      GpsData.countDocuments(query),
    ]);

    res.json({
      success: true,
      data,
      pagination: {
        page: Number(page),
        limit: Number(limit),
        total,
        pages: Math.ceil(total / Number(limit)),
      },
    });
  } catch (error) {
    logger.error("User data fetch error:", error);
    res.status(500).json({
      success: false,
      error: "Internal server error",
    });
  }
});

/**
 * GET /api/gps/stats/:userId
 * Get aggregated stats for a user.
 */
router.get("/stats/:userId", requireDB, async (req, res) => {
  try {
    const { userId } = req.params;

    const stats = await GpsData.aggregate([
      { $match: { user_id: userId } },
      {
        $group: {
          _id: "$activity_type",
          count: { $sum: 1 },
          avg_speed: { $avg: "$speed" },
          max_speed: { $max: "$speed" },
          min_accuracy: { $min: "$accuracy" },
          avg_accuracy: { $avg: "$accuracy" },
        },
      },
    ]);

    const totalPoints = await GpsData.countDocuments({ user_id: userId });

    res.json({
      success: true,
      data: {
        user_id: userId,
        total_points: totalPoints,
        activity_breakdown: stats,
      },
    });
  } catch (error) {
    logger.error("Stats fetch error:", error);
    res.status(500).json({
      success: false,
      error: "Internal server error",
    });
  }
});

/**
 * GET /api/gps/health
 * Health check endpoint.
 */
router.get("/health", (req, res) => {
  res.json({
    success: true,
    status: "healthy",
    timestamp: new Date().toISOString(),
    uptime: process.uptime(),
  });
});

module.exports = router;
