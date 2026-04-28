const mongoose = require("mongoose");

/**
 * GPS Data Schema
 * Stores raw GPS telemetry data with mandatory enrichment fields.
 * Indexed for high-throughput queries partitioned by user_id.
 */
const gpsDataSchema = new mongoose.Schema(
  {
    // --- Core Identification ---
    user_id: {
      type: String,
      required: true,
      index: true,
    },
    vin: {
      type: String,
      required: true,
      index: true,
    },

    // --- GeoJSON Location ---
    location: {
      type: {
        type: String,
        enum: ["Point"],
        required: true,
        default: "Point",
      },
      coordinates: {
        type: [Number], // [lng, lat]
        required: true,
        validate: {
          validator: function (coords) {
            if (!coords || coords.length !== 2) return false;
            const [lng, lat] = coords;
            return lng >= -180 && lng <= 180 && lat >= -90 && lat <= 90;
          },
          message: "Invalid coordinates: [lng, lat] must be valid ranges",
        },
      },
    },

    // --- GPS Metadata ---
    geoHash: {
      type: String,
      index: true,
    },
    accuracy: {
      type: Number,
      required: true,
      min: 0,
    },
    speed: {
      type: Number,
      required: true,
      min: 0,
    },
    soc: {
      type: Number, // State of Charge
      default: null,
    },
    gps_TimeStamp: {
      type: Number,
      required: true,
      index: true,
    },
    activity_type: {
      type: String,
      enum: ["STAY", "WALK", "DRIVE", "UNKNOWN"],
      default: "UNKNOWN",
    },

    // --- Mandatory Additional Fields ---
    heading: {
      type: Number,
      min: 0,
      max: 360,
      default: 0,
    },
    device_type: {
      type: String,
      default: "unknown",
    },
    trip_id: {
      type: String,
      default: null,
      index: true,
    },
    day_of_week: {
      type: String,
      enum: [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
      ],
    },
    is_weekend: {
      type: Boolean,
      default: false,
    },
    time_of_day: {
      type: String,
      enum: ["morning", "afternoon", "evening", "night"],
    },

    // --- Timestamps ---
    createdOn: {
      type: Number,
      default: () => Date.now(),
    },
    updatedOn: {
      type: Number,
      default: () => Date.now(),
    },

    // --- Processing Status ---
    processed: {
      type: Boolean,
      default: false,
      index: true,
    },
  },
  {
    timestamps: false,
    collection: "gps_data",
  }
);

// ─── Indexes for high-performance queries ───
gpsDataSchema.index({ location: "2dsphere" });
gpsDataSchema.index({ user_id: 1, gps_TimeStamp: 1 });
gpsDataSchema.index({ user_id: 1, processed: 1 });
gpsDataSchema.index({ user_id: 1, activity_type: 1 });
gpsDataSchema.index({ gps_TimeStamp: 1 }, { expireAfterSeconds: 7776000 }); // 90 days TTL

// ─── Pre-save hook: auto-classify movement ───
gpsDataSchema.pre("save", function (next) {
  if (this.speed < 2) {
    this.activity_type = "STAY";
  } else if (this.speed < 10) {
    this.activity_type = "WALK";
  } else {
    this.activity_type = "DRIVE";
  }
  this.updatedOn = Date.now();
  next();
});

// ─── Static: bulk insert with ordered=false for speed ───
gpsDataSchema.statics.bulkInsertGPS = async function (dataArray) {
  return this.insertMany(dataArray, { ordered: false });
};

// ─── Static: get unprocessed data for a user ───
gpsDataSchema.statics.getUnprocessedByUser = async function (
  userId,
  limit = 10000
) {
  return this.find({ user_id: userId, processed: false })
    .sort({ gps_TimeStamp: 1 })
    .limit(limit)
    .lean();
};

// ─── Static: mark records as processed ───
gpsDataSchema.statics.markProcessed = async function (ids) {
  return this.updateMany(
    { _id: { $in: ids } },
    { $set: { processed: true, updatedOn: Date.now() } }
  );
};

const GpsData = mongoose.model("GpsData", gpsDataSchema);

module.exports = GpsData;
