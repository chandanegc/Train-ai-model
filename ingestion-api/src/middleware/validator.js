const Joi = require("joi");

/**
 * Joi schema for a single GPS data point.
 */
const gpsPointSchema = Joi.object({
  user_id: Joi.string().required().trim().max(128),
  vin: Joi.string().required().trim().max(64),

  location: Joi.object({
    type: Joi.string().valid("Point").default("Point"),
    coordinates: Joi.array()
      .items(Joi.number())
      .length(2)
      .required()
      .custom((value, helpers) => {
        const [lng, lat] = value;
        if (lng < -180 || lng > 180 || lat < -90 || lat > 90) {
          return helpers.error("any.invalid");
        }
        return value;
      }, "coordinate validation"),
  }).required(),

  geoHash: Joi.string().allow(null, "").optional(),
  accuracy: Joi.number().min(0).required(),
  speed: Joi.number().min(0).required(),
  soc: Joi.number().allow(null).optional(),
  gps_TimeStamp: Joi.number().required(),
  activity_type: Joi.string()
    .valid("STAY", "WALK", "DRIVE", "UNKNOWN")
    .optional(),

  // Additional fields (auto-populated if missing)
  heading: Joi.number().min(0).max(360).optional(),
  device_type: Joi.string().max(64).optional(),
  trip_id: Joi.string().max(128).allow(null, "").optional(),
  day_of_week: Joi.string().optional(),
  is_weekend: Joi.boolean().optional(),
  time_of_day: Joi.string().optional(),

  createdOn: Joi.number().optional(),
  updatedOn: Joi.number().optional(),
});

/**
 * Schema for batch GPS ingestion.
 */
const gpsBatchSchema = Joi.object({
  data: Joi.array().items(gpsPointSchema).min(1).max(10000).required(),
});

/**
 * Express middleware: validate single GPS point (req.body).
 */
function validateSingleGps(req, res, next) {
  const { error, value } = gpsPointSchema.validate(req.body, {
    abortEarly: false,
    stripUnknown: true,
  });

  if (error) {
    return res.status(400).json({
      success: false,
      error: "Validation failed",
      details: error.details.map((d) => d.message),
    });
  }

  req.body = value;
  next();
}

/**
 * Express middleware: validate batch GPS data (req.body.data[]).
 */
function validateBatchGps(req, res, next) {
  const { error, value } = gpsBatchSchema.validate(req.body, {
    abortEarly: false,
    stripUnknown: true,
  });

  if (error) {
    return res.status(400).json({
      success: false,
      error: "Validation failed",
      details: error.details.map((d) => d.message),
    });
  }

  req.body = value;
  next();
}

module.exports = { validateSingleGps, validateBatchGps, gpsPointSchema };
