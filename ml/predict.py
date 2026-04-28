"""
GPS Mobility Intelligence System - Prediction Module
Loads trained models and serves predictions.
"""

import os
import sys
import json
import logging
import numpy as np
import joblib
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "processing"))
from config import config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ml.predict")


class MobilityPredictor:
    """
    Unified prediction interface for both models:
    - Place Classification (RandomForest)
    - Next Location Prediction (Markov Chain)

    Loads persisted models from disk and serves real-time predictions.
    """

    def __init__(self, model_dir: str = None):
        self.model_dir = model_dir or config.ml.model_dir
        self.place_model = None
        self.place_scaler = None
        self.place_meta = None
        self.markov_state = None
        self._loaded = False

    def load_models(self):
        """Load all trained models from disk."""
        # Load place classifier
        place_model_path = os.path.join(self.model_dir, config.ml.place_classifier_path)
        place_scaler_path = os.path.join(self.model_dir, "place_scaler.joblib")
        place_meta_path = os.path.join(self.model_dir, "place_classifier_meta.json")

        if os.path.exists(place_model_path):
            self.place_model = joblib.load(place_model_path)
            self.place_scaler = joblib.load(place_scaler_path)
            with open(place_meta_path) as f:
                self.place_meta = json.load(f)
            logger.info("Place classifier loaded successfully")
        else:
            logger.warning(f"Place classifier not found at {place_model_path}")

        # Load Markov model
        markov_path = os.path.join(self.model_dir, config.ml.markov_model_path)
        if os.path.exists(markov_path):
            self.markov_state = joblib.load(markov_path)
            logger.info("Markov model loaded successfully")
        else:
            logger.warning(f"Markov model not found at {markov_path}")

        self._loaded = True

    def predict_place(self, features: Dict[str, float]) -> Dict[str, Any]:
        """
        Predict place type (HOME/OFFICE/OTHER) from cluster features.

        Args:
            features: Dict with keys matching training feature names.

        Returns:
            Prediction with label, confidence, and probabilities.
        """
        if not self.place_model:
            return {"error": "Place classifier not loaded"}

        feature_names = self.place_meta.get("feature_names", [])
        label_names = self.place_meta.get("label_names", ["HOME", "OFFICE", "OTHER"])

        X = np.array([[features.get(f, 0) for f in feature_names]])
        X_scaled = self.place_scaler.transform(X)

        prediction = self.place_model.predict(X_scaled)[0]
        probabilities = self.place_model.predict_proba(X_scaled)[0]

        return {
            "predicted_label": label_names[int(prediction)],
            "confidence": round(float(max(probabilities)), 4),
            "probabilities": {
                name: round(float(prob), 4)
                for name, prob in zip(label_names, probabilities)
            },
        }

    def predict_next_location(
        self,
        current_location: str,
        time_of_day: Optional[str] = None,
        top_k: int = 3,
    ) -> Dict[str, Any]:
        """
        Predict next location using Markov Chain.

        Args:
            current_location: Current state label.
            time_of_day: Optional time context.
            top_k: Number of top predictions.

        Returns:
            Ranked predictions with probabilities.
        """
        if not self.markov_state:
            return {"error": "Markov model not loaded"}

        # Get transition probabilities
        probs = {}
        if time_of_day and "time_probs" in self.markov_state:
            time_probs = self.markov_state["time_probs"]
            probs = time_probs.get(time_of_day, {}).get(current_location, {})

        if not probs:
            probs = self.markov_state.get("transition_probs", {}).get(current_location, {})

        if not probs:
            return {
                "current": current_location,
                "predictions": [],
                "message": "No data for this state",
            }

        ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)[:top_k]

        return {
            "current": current_location,
            "time_of_day": time_of_day,
            "predictions": [
                {"location": loc, "probability": prob}
                for loc, prob in ranked
            ],
            "most_likely": ranked[0][0] if ranked else None,
        }

    def get_user_routine(self) -> Dict[str, Any]:
        """
        Generate a predicted daily routine.

        Returns:
            Dict mapping time periods to predicted locations.
        """
        if not self.markov_state:
            return {"error": "Markov model not loaded"}

        time_slots = ["night", "morning", "afternoon", "evening"]
        routine = {}
        current = "HOME"

        for slot in time_slots:
            prediction = self.predict_next_location(current, time_of_day=slot)
            most_likely = prediction.get("most_likely", current)
            routine[slot] = {
                "predicted_location": most_likely,
                "confidence": (
                    prediction["predictions"][0]["probability"]
                    if prediction.get("predictions")
                    else 0
                ),
            }
            current = most_likely

        return {
            "daily_routine": routine,
            "pattern_summary": " → ".join(
                info["predicted_location"] for info in routine.values()
            ),
        }

    def detect_anomaly(
        self,
        current_location: str,
        next_location: str,
        time_of_day: Optional[str] = None,
        threshold: float = 0.05,
    ) -> Dict[str, Any]:
        """
        Detect if a transition is anomalous.

        An anomaly is when the actual next location has a very low
        transition probability from the current location.

        Args:
            current_location: Where the user is now.
            next_location: Where they went.
            time_of_day: Time context.
            threshold: Probability below which the transition is anomalous.

        Returns:
            Dict with is_anomaly flag and details.
        """
        prediction = self.predict_next_location(current_location, time_of_day)

        # Find the probability of the actual transition
        actual_prob = 0
        for p in prediction.get("predictions", []):
            if p["location"] == next_location:
                actual_prob = p["probability"]
                break

        is_anomaly = actual_prob < threshold and actual_prob > 0 or actual_prob == 0

        return {
            "is_anomaly": is_anomaly,
            "transition": f"{current_location} → {next_location}",
            "probability": actual_prob,
            "threshold": threshold,
            "expected": prediction.get("most_likely"),
            "expected_probability": (
                prediction["predictions"][0]["probability"]
                if prediction.get("predictions")
                else 0
            ),
        }
