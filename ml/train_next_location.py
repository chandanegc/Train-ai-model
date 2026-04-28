"""
GPS Mobility Intelligence System - Next Location Predictor (ML Model 2)
Uses Markov Chain to predict the next location based on movement sequences.
"""

import os
import sys
import json
import logging
import numpy as np
import joblib
from collections import defaultdict
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

# Add processing directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "processing"))

from config import config
from pipeline import GPSPipeline, generate_demo_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-20s | %(levelname)-5s | %(message)s",
)
logger = logging.getLogger("ml.next_location")


class MarkovChainPredictor:
    """
    Predicts the next location using a first-order Markov Chain.

    Transition matrix is built from sequences of cluster visits.
    Each state is a cluster_id (or label like HOME/OFFICE/OTHER).

    Supports:
    - Label-based transitions (HOME → OFFICE → HOME)
    - Time-aware transitions (morning transitions vs evening)
    - Probability ranking of next locations

    Upgradeable to LSTM for sequence-based deep learning.
    """

    def __init__(self, model_dir: str = None):
        self.model_dir = model_dir or config.ml.model_dir
        os.makedirs(self.model_dir, exist_ok=True)

        # Transition counts: {current_state: {next_state: count}}
        self.transition_counts = defaultdict(lambda: defaultdict(int))

        # Transition probabilities (computed after training)
        self.transition_probs = {}

        # Time-aware transitions
        self.time_transitions = {
            "morning": defaultdict(lambda: defaultdict(int)),
            "afternoon": defaultdict(lambda: defaultdict(int)),
            "evening": defaultdict(lambda: defaultdict(int)),
            "night": defaultdict(lambda: defaultdict(int)),
        }
        self.time_probs = {}

        # State mapping
        self.states = set()
        self.cluster_info = {}  # cluster_id → {label, lat, lng}

    def train_from_pipeline(self, num_demo_users: int = 20) -> dict:
        """
        Train the Markov model from pipeline-processed synthetic data.

        Args:
            num_demo_users: Number of synthetic users for training.

        Returns:
            Training metrics dict.
        """
        logger.info(f"Generating sequences from {num_demo_users} synthetic users...")

        pipeline = GPSPipeline()
        all_sequences = []
        all_timed_sequences = []

        for i in range(num_demo_users):
            user_id = f"markov_user_{i:04d}"
            demo_data = generate_demo_data(user_id)
            result = pipeline.process_user(user_id, records=demo_data)

            if result.get("status") != "success":
                continue

            clusters = result.get("clusters", [])
            stay_points = result.get("stay_points", [])

            # Store cluster info
            for c in clusters:
                cid = c["cluster_id"]
                self.cluster_info[cid] = {
                    "label": c.get("label", "OTHER"),
                    "lat": c.get("center_lat"),
                    "lng": c.get("center_lng"),
                }

            # Build visit sequence from stay points
            sequence = self._build_sequence(stay_points, clusters)
            if sequence:
                all_sequences.append(sequence)

            timed = self._build_timed_sequence(stay_points, clusters)
            if timed:
                all_timed_sequences.extend(timed)

        if not all_sequences:
            logger.error("No valid sequences generated")
            return {"error": "No sequences"}

        logger.info(f"Built {len(all_sequences)} user sequences")

        return self.train(all_sequences, all_timed_sequences)

    def _build_sequence(
        self,
        stay_points: List[Dict],
        clusters: List[Dict]
    ) -> List[str]:
        """
        Build a sequence of cluster labels from stay points.
        Maps each stay point to its nearest cluster label.
        """
        if not clusters:
            return []

        from utils import haversine_distance

        sequence = []
        for sp in sorted(stay_points, key=lambda x: x["start_time"]):
            # Find nearest cluster
            min_dist = float("inf")
            nearest_label = "OTHER"

            for c in clusters:
                dist = haversine_distance(
                    sp["lat"], sp["lng"],
                    c["center_lat"], c["center_lng"]
                )
                if dist < min_dist:
                    min_dist = dist
                    nearest_label = c.get("label", "OTHER")

            # Deduplicate consecutive same labels
            if not sequence or sequence[-1] != nearest_label:
                sequence.append(nearest_label)

        return sequence

    def _build_timed_sequence(
        self,
        stay_points: List[Dict],
        clusters: List[Dict]
    ) -> List[Tuple[str, str, str]]:
        """
        Build timed transitions: (time_of_day, current_label, next_label).
        """
        if not clusters:
            return []

        from utils import haversine_distance, get_hour

        sorted_sp = sorted(stay_points, key=lambda x: x["start_time"])
        transitions = []

        for i in range(len(sorted_sp) - 1):
            sp_curr = sorted_sp[i]
            sp_next = sorted_sp[i + 1]

            # Find nearest clusters
            curr_label = self._find_nearest_label(sp_curr, clusters)
            next_label = self._find_nearest_label(sp_next, clusters)

            # Time of day
            hour = sp_curr.get("start_hour", get_hour(sp_curr["start_time"]))
            if 6 <= hour < 12:
                tod = "morning"
            elif 12 <= hour < 17:
                tod = "afternoon"
            elif 17 <= hour < 22:
                tod = "evening"
            else:
                tod = "night"

            transitions.append((tod, curr_label, next_label))

        return transitions

    def _find_nearest_label(self, sp: Dict, clusters: List[Dict]) -> str:
        """Find the label of the nearest cluster to a stay point."""
        from utils import haversine_distance

        min_dist = float("inf")
        nearest = "OTHER"

        for c in clusters:
            dist = haversine_distance(
                sp["lat"], sp["lng"],
                c["center_lat"], c["center_lng"]
            )
            if dist < min_dist:
                min_dist = dist
                nearest = c.get("label", "OTHER")

        return nearest

    def train(
        self,
        sequences: List[List[str]],
        timed_transitions: List[Tuple[str, str, str]] = None,
    ) -> dict:
        """
        Train the Markov Chain from visit sequences.

        Args:
            sequences: List of label sequences per user.
            timed_transitions: Optional list of (time_of_day, from, to) tuples.

        Returns:
            Training metrics.
        """
        logger.info(f"Training Markov Chain on {len(sequences)} sequences...")

        # Build transition counts
        total_transitions = 0
        for seq in sequences:
            for i in range(len(seq) - 1):
                current = seq[i]
                next_state = seq[i + 1]
                self.transition_counts[current][next_state] += 1
                self.states.add(current)
                self.states.add(next_state)
                total_transitions += 1

        # Build time-aware transitions
        if timed_transitions:
            for tod, curr, nxt in timed_transitions:
                self.time_transitions[tod][curr][nxt] += 1

        # Compute probabilities
        self.transition_probs = self._counts_to_probs(self.transition_counts)

        for tod in self.time_transitions:
            self.time_probs[tod] = self._counts_to_probs(self.time_transitions[tod])

        # Metrics
        metrics = {
            "total_sequences": len(sequences),
            "total_transitions": total_transitions,
            "states": sorted(list(self.states)),
            "transition_matrix": {
                k: dict(v) for k, v in self.transition_probs.items()
            },
            "time_aware_matrices": {
                tod: {k: dict(v) for k, v in probs.items()}
                for tod, probs in self.time_probs.items()
            },
            "trained_at": datetime.utcnow().isoformat(),
        }

        logger.info(f"States: {sorted(self.states)}")
        logger.info(f"Transition matrix:")
        for state, transitions in self.transition_probs.items():
            logger.info(f"  {state} → {dict(transitions)}")

        # Save model
        self._save_model(metrics)

        return metrics

    def _counts_to_probs(self, counts: dict) -> dict:
        """Convert transition counts to probabilities."""
        probs = {}
        for state, next_states in counts.items():
            total = sum(next_states.values())
            probs[state] = {
                ns: round(count / total, 4)
                for ns, count in next_states.items()
            }
        return probs

    def predict_next(
        self,
        current_location: str,
        time_of_day: Optional[str] = None,
        top_k: int = 3
    ) -> Dict[str, Any]:
        """
        Predict the next location given current state.

        Args:
            current_location: Current cluster label (HOME/OFFICE/OTHER).
            time_of_day: Optional time context for time-aware prediction.
            top_k: Number of top predictions to return.

        Returns:
            Dict with ranked predictions and probabilities.
        """
        # Use time-aware transitions if available
        probs = {}
        if time_of_day and time_of_day in self.time_probs:
            probs = self.time_probs[time_of_day].get(current_location, {})

        # Fall back to general transitions
        if not probs:
            probs = self.transition_probs.get(current_location, {})

        if not probs:
            return {
                "current": current_location,
                "predictions": [],
                "message": "No transition data available for this state",
            }

        # Sort by probability
        ranked = sorted(probs.items(), key=lambda x: x[1], reverse=True)[:top_k]

        return {
            "current": current_location,
            "time_of_day": time_of_day,
            "predictions": [
                {
                    "location": loc,
                    "probability": prob,
                    "cluster_info": self.cluster_info.get(loc, {}),
                }
                for loc, prob in ranked
            ],
            "most_likely": ranked[0][0] if ranked else None,
        }

    def get_daily_routine(self, time_slots: List[str] = None) -> Dict[str, Any]:
        """
        Generate a predicted daily routine based on time-aware transitions.

        Args:
            time_slots: List of time periods to predict for.

        Returns:
            Dict mapping time periods to most likely locations.
        """
        if time_slots is None:
            time_slots = ["night", "morning", "afternoon", "evening"]

        routine = {}
        current = "HOME"  # Start from home in the morning

        for slot in time_slots:
            prediction = self.predict_next(current, time_of_day=slot)
            most_likely = prediction.get("most_likely", current)
            routine[slot] = {
                "predicted_location": most_likely,
                "confidence": (
                    prediction["predictions"][0]["probability"]
                    if prediction.get("predictions")
                    else 0
                ),
                "alternatives": prediction.get("predictions", [])[1:],
            }
            current = most_likely

        return routine

    def _save_model(self, metrics: dict):
        """Save model state."""
        model_path = os.path.join(self.model_dir, config.ml.markov_model_path)
        meta_path = os.path.join(self.model_dir, "markov_model_meta.json")

        model_state = {
            "transition_counts": {
                k: dict(v) for k, v in self.transition_counts.items()
            },
            "transition_probs": self.transition_probs,
            "time_transitions": {
                tod: {k: dict(v) for k, v in counts.items()}
                for tod, counts in self.time_transitions.items()
            },
            "time_probs": self.time_probs,
            "states": list(self.states),
            "cluster_info": self.cluster_info,
        }

        joblib.dump(model_state, model_path)

        with open(meta_path, "w") as f:
            json.dump(metrics, f, indent=2, default=str)

        logger.info(f"Markov model saved to {model_path}")

    def load_model(self):
        """Load a previously saved model."""
        model_path = os.path.join(self.model_dir, config.ml.markov_model_path)

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"No model found at {model_path}")

        state = joblib.load(model_path)

        self.transition_counts = defaultdict(
            lambda: defaultdict(int),
            {k: defaultdict(int, v) for k, v in state["transition_counts"].items()}
        )
        self.transition_probs = state["transition_probs"]
        self.time_transitions = {
            tod: defaultdict(
                lambda: defaultdict(int),
                {k: defaultdict(int, v) for k, v in counts.items()}
            )
            for tod, counts in state["time_transitions"].items()
        }
        self.time_probs = state["time_probs"]
        self.states = set(state["states"])
        self.cluster_info = state.get("cluster_info", {})

        logger.info(f"Model loaded from {model_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train Next Location Predictor")
    parser.add_argument("--num-users", type=int, default=20, help="Synthetic users")
    parser.add_argument("--predict", type=str, help="Predict next from given location")
    parser.add_argument("--time", type=str, help="Time of day for prediction")
    parser.add_argument("--routine", action="store_true", help="Show daily routine")

    args = parser.parse_args()

    predictor = MarkovChainPredictor()

    if args.predict or args.routine:
        # Load and predict
        predictor.load_model()
        if args.predict:
            result = predictor.predict_next(args.predict, time_of_day=args.time)
            print(json.dumps(result, indent=2, default=str))
        if args.routine:
            routine = predictor.get_daily_routine()
            print(json.dumps(routine, indent=2, default=str))
    else:
        # Train
        metrics = predictor.train_from_pipeline(num_demo_users=args.num_users)
        print("\n" + "=" * 60)
        print("MARKOV CHAIN TRAINING COMPLETE")
        print("=" * 60)
        print(json.dumps(metrics, indent=2, default=str))

        # Demo prediction
        print("\n--- Demo Predictions ---")
        for loc in ["HOME", "OFFICE", "OTHER"]:
            result = predictor.predict_next(loc)
            print(f"\nFrom {loc}:")
            for p in result.get("predictions", []):
                print(f"  → {p['location']}: {p['probability']:.2%}")

        print("\n--- Predicted Daily Routine ---")
        routine = predictor.get_daily_routine()
        for slot, info in routine.items():
            print(f"  {slot}: {info['predicted_location']} (confidence: {info['confidence']:.2%})")
