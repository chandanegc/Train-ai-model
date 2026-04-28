"""
GPS Mobility Intelligence System - Prediction REST API
Flask application serving ML predictions via REST endpoints.
"""

import os
import sys
import logging
from flask import Flask, jsonify
from flask_cors import CORS

# Add project paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ml"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "processing"))

from predict import MobilityPredictor
from routes.predictions import create_prediction_blueprint

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-20s | %(levelname)-5s | %(message)s",
)
logger = logging.getLogger("prediction_api")


def create_app() -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    CORS(app)

    # Configuration
    app.config["JSON_SORT_KEYS"] = False
    app.config["JSONIFY_PRETTYPRINT_REGULAR"] = True

    # Initialize predictor
    predictor = MobilityPredictor()
    try:
        predictor.load_models()
        logger.info("ML models loaded successfully")
    except Exception as e:
        logger.warning(f"Could not load ML models: {e}")
        logger.warning("API will start but predictions may not work until models are trained")

    # Store predictor in app context
    app.predictor = predictor

    # Register blueprints
    prediction_bp = create_prediction_blueprint(predictor)
    app.register_blueprint(prediction_bp, url_prefix="/api")

    # Root endpoint
    @app.route("/")
    def index():
        return jsonify({
            "service": "GPS Mobility Intelligence System - Prediction API",
            "version": "1.0.0",
            "endpoints": {
                "predict_location": {
                    "method": "POST",
                    "url": "/api/predict-location",
                    "body": {
                        "current_location": "HOME | OFFICE | OTHER",
                        "time_of_day": "morning | afternoon | evening | night (optional)",
                        "top_k": "number (optional, default 3)"
                    }
                },
                "classify_place": {
                    "method": "POST",
                    "url": "/api/classify-place",
                    "body": {
                        "center_lat": "number",
                        "center_lng": "number",
                        "visit_count": "number",
                        "avg_duration": "number",
                        "night_visit_count": "number",
                        "day_visit_count": "number",
                        "weekday_ratio": "number",
                        "weekend_ratio": "number"
                    }
                },
                "user_routine": {
                    "method": "GET",
                    "url": "/api/user-routine"
                },
                "detect_anomaly": {
                    "method": "POST",
                    "url": "/api/detect-anomaly",
                    "body": {
                        "current_location": "string",
                        "next_location": "string",
                        "time_of_day": "string (optional)"
                    }
                },
                "health": {
                    "method": "GET",
                    "url": "/api/health"
                }
            }
        })

    # Error handlers
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"success": False, "error": "Bad request", "message": str(e)}), 400

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"success": False, "error": "Not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"success": False, "error": "Internal server error"}), 500

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PREDICTION_API_PORT", 5000))
    app = create_app()
    logger.info(f"🧠 Prediction API starting on port {port}")
    app.run(host="0.0.0.0", port=port, debug=True)
