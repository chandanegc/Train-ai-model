"""
GPS Mobility Intelligence System - Prediction API Routes
REST endpoints for /predict-location, /user-routine, /classify-place, /detect-anomaly.
"""

import logging
from flask import Blueprint, request, jsonify
from datetime import datetime

logger = logging.getLogger("prediction_api.routes")


def create_prediction_blueprint(predictor):
    """
    Factory function to create the prediction blueprint with injected predictor.

    Args:
        predictor: MobilityPredictor instance with loaded models.

    Returns:
        Flask Blueprint with all prediction routes.
    """
    bp = Blueprint("predictions", __name__)

    # ─── POST /api/predict-location ───

    @bp.route("/predict-location", methods=["POST"])
    def predict_location():
        """
        Predict the next likely location.

        Request body:
        {
            "current_location": "HOME",        # required
            "time_of_day": "morning",           # optional
            "top_k": 3                          # optional
        }

        Response:
        {
            "success": true,
            "data": {
                "current": "HOME",
                "most_likely": "OFFICE",
                "predictions": [...]
            }
        }
        """
        try:
            data = request.get_json()

            if not data or "current_location" not in data:
                return jsonify({
                    "success": False,
                    "error": "Missing required field: current_location",
                }), 400

            current = data["current_location"].upper()
            time_of_day = data.get("time_of_day")
            top_k = data.get("top_k", 3)

            # Validate inputs
            valid_locations = {"HOME", "OFFICE", "OTHER"}
            valid_times = {"morning", "afternoon", "evening", "night", None}

            if current not in valid_locations:
                return jsonify({
                    "success": False,
                    "error": f"Invalid location. Must be one of: {valid_locations}",
                }), 400

            if time_of_day and time_of_day.lower() not in valid_times:
                return jsonify({
                    "success": False,
                    "error": f"Invalid time_of_day. Must be one of: {valid_times - {None}}",
                }), 400

            result = predictor.predict_next_location(
                current_location=current,
                time_of_day=time_of_day.lower() if time_of_day else None,
                top_k=int(top_k),
            )

            return jsonify({
                "success": True,
                "data": result,
                "timestamp": datetime.utcnow().isoformat(),
            })

        except Exception as e:
            logger.error(f"Prediction error: {e}", exc_info=True)
            return jsonify({
                "success": False,
                "error": str(e),
            }), 500

    # ─── POST /api/classify-place ───

    @bp.route("/classify-place", methods=["POST"])
    def classify_place():
        """
        Classify a location cluster as HOME/OFFICE/OTHER.

        Request body:
        {
            "center_lat": 28.6139,
            "center_lng": 77.2090,
            "visit_count": 50,
            "avg_duration": 28800,
            "night_visit_count": 30,
            "day_visit_count": 20,
            "weekday_ratio": 0.6,
            "weekend_ratio": 0.4,
            "std_duration": 3600,
            "hour_entropy": 2.5,
            "peak_hour": 22,
            "night_ratio": 0.6
        }

        Response:
        {
            "success": true,
            "data": {
                "predicted_label": "HOME",
                "confidence": 0.92,
                "probabilities": {...}
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return jsonify({
                    "success": False,
                    "error": "Request body is required",
                }), 400

            required_fields = ["center_lat", "center_lng", "visit_count", "avg_duration"]
            missing = [f for f in required_fields if f not in data]
            if missing:
                return jsonify({
                    "success": False,
                    "error": f"Missing required fields: {missing}",
                }), 400

            result = predictor.predict_place(data)

            return jsonify({
                "success": True,
                "data": result,
                "timestamp": datetime.utcnow().isoformat(),
            })

        except Exception as e:
            logger.error(f"Classification error: {e}", exc_info=True)
            return jsonify({
                "success": False,
                "error": str(e),
            }), 500

    # ─── GET /api/user-routine ───

    @bp.route("/user-routine", methods=["GET"])
    def user_routine():
        """
        Get predicted daily routine.

        Response:
        {
            "success": true,
            "data": {
                "daily_routine": {
                    "night": {"predicted_location": "HOME", "confidence": 0.95},
                    "morning": {"predicted_location": "OFFICE", "confidence": 0.85},
                    ...
                },
                "pattern_summary": "HOME → OFFICE → HOME → HOME"
            }
        }
        """
        try:
            result = predictor.get_user_routine()

            if "error" in result:
                return jsonify({
                    "success": False,
                    "error": result["error"],
                }), 503

            return jsonify({
                "success": True,
                "data": result,
                "timestamp": datetime.utcnow().isoformat(),
            })

        except Exception as e:
            logger.error(f"Routine prediction error: {e}", exc_info=True)
            return jsonify({
                "success": False,
                "error": str(e),
            }), 500

    # ─── POST /api/detect-anomaly ───

    @bp.route("/detect-anomaly", methods=["POST"])
    def detect_anomaly():
        """
        Detect if a location transition is anomalous.

        Request body:
        {
            "current_location": "HOME",
            "next_location": "OTHER",
            "time_of_day": "night"          # optional
        }

        Response:
        {
            "success": true,
            "data": {
                "is_anomaly": true,
                "transition": "HOME → OTHER",
                "probability": 0.02,
                "expected": "HOME"
            }
        }
        """
        try:
            data = request.get_json()
            if not data:
                return jsonify({
                    "success": False,
                    "error": "Request body is required",
                }), 400

            required = ["current_location", "next_location"]
            missing = [f for f in required if f not in data]
            if missing:
                return jsonify({
                    "success": False,
                    "error": f"Missing required fields: {missing}",
                }), 400

            result = predictor.detect_anomaly(
                current_location=data["current_location"].upper(),
                next_location=data["next_location"].upper(),
                time_of_day=data.get("time_of_day"),
                threshold=data.get("threshold", 0.05),
            )

            return jsonify({
                "success": True,
                "data": result,
                "timestamp": datetime.utcnow().isoformat(),
            })

        except Exception as e:
            logger.error(f"Anomaly detection error: {e}", exc_info=True)
            return jsonify({
                "success": False,
                "error": str(e),
            }), 500

    # ─── GET /api/health ───

    @bp.route("/health", methods=["GET"])
    def health():
        """Health check endpoint."""
        models_status = {
            "place_classifier": predictor.place_model is not None,
            "markov_chain": predictor.markov_state is not None,
        }

        return jsonify({
            "success": True,
            "status": "healthy" if any(models_status.values()) else "degraded",
            "models": models_status,
            "timestamp": datetime.utcnow().isoformat(),
        })

    return bp
