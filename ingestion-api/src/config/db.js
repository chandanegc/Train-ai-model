const mongoose = require("mongoose");
const logger = require("../utils/logger");

const connectDB = async () => {
  try {
    const uri = process.env.MONGODB_URI || "mongodb://localhost:27017/gps_mobility";

    await mongoose.connect(uri, {
      maxPoolSize: 50,
      minPoolSize: 10,
      socketTimeoutMS: 45000,
      serverSelectionTimeoutMS: 5000,
      heartbeatFrequencyMS: 10000,
    });

    logger.info(`MongoDB connected: ${mongoose.connection.host}`);

    mongoose.connection.on("error", (err) => {
      logger.error("MongoDB connection error:", err);
    });

    mongoose.connection.on("disconnected", () => {
      logger.warn("MongoDB disconnected. Attempting reconnection...");
    });
  } catch (error) {
    logger.error("MongoDB connection failed:", error.message);
    logger.warn("⚠️  Server will start WITHOUT database. APIs requiring DB will return 503.");
    logger.warn("💡 To fix: Start MongoDB locally or set MONGODB_URI to a MongoDB Atlas URI in .env");
  }
};

module.exports = connectDB;
