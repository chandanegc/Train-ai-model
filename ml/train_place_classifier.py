"""
GPS Mobility Intelligence System - Place Classifier Training (ML Model 1)
Trains a RandomForest classifier to predict HOME / OFFICE / OTHER.
"""

import os
import sys
import json
import logging
import numpy as np
import joblib
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.preprocessing import StandardScaler

# Add processing directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "processing"))

from config import config
from pipeline import GPSPipeline, generate_demo_data
from feature_engineer import FeatureEngineer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)-20s | %(levelname)-5s | %(message)s",
)
logger = logging.getLogger("ml.place_classifier")


class PlaceClassifierTrainer:
    """
    Trains a place classification model to predict:
    HOME (0), OFFICE (1), OTHER (2)

    Input features:
        - center_lat, center_lng
        - visit_count, avg_duration
        - night_visit_count, day_visit_count
        - weekday_ratio, weekend_ratio
        - std_duration, hour_entropy
        - peak_hour, night_ratio

    Uses RandomForest as the primary model with optional
    GradientBoosting for comparison.
    """

    def __init__(self, model_dir: str = None):
        self.model_dir = model_dir or config.ml.model_dir
        os.makedirs(self.model_dir, exist_ok=True)

        self.scaler = StandardScaler()
        self.model = RandomForestClassifier(
            n_estimators=config.ml.n_estimators,
            max_depth=10,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=config.ml.random_state,
            class_weight="balanced",  # Handle class imbalance
            n_jobs=-1,
        )

        self.label_names = ["HOME", "OFFICE", "OTHER"]
        self.feature_names = []

    def train_from_pipeline(self, num_demo_users: int = 20) -> dict:
        """
        Generate training data from the pipeline using synthetic data
        for multiple users, then train the model.

        Args:
            num_demo_users: Number of synthetic users to generate.

        Returns:
            Training metrics dict.
        """
        logger.info(f"Generating training data from {num_demo_users} synthetic users...")

        pipeline = GPSPipeline()
        feature_eng = FeatureEngineer(config)
        all_features = []

        for i in range(num_demo_users):
            user_id = f"train_user_{i:04d}"
            demo_data = generate_demo_data(user_id)
            result = pipeline.process_user(user_id, records=demo_data)

            if result.get("status") == "success" and result.get("features"):
                all_features.extend(result["features"])

        if len(all_features) < 5:
            logger.error(f"Not enough training data: {len(all_features)} samples")
            return {"error": "Insufficient training data"}

        logger.info(f"Collected {len(all_features)} feature vectors from {num_demo_users} users")

        # Convert to ML-ready format
        X, y, self.feature_names = feature_eng.to_ml_vectors(all_features)

        return self.train(X, y)

    def train(self, X: np.ndarray, y: np.ndarray) -> dict:
        """
        Train the classifier.

        Args:
            X: Feature matrix (n_samples, n_features)
            y: Label array

        Returns:
            Dict with accuracy, classification report, etc.
        """
        logger.info(f"Training with {X.shape[0]} samples, {X.shape[1]} features")
        logger.info(f"Class distribution: {dict(zip(*np.unique(y, return_counts=True)))}")

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            test_size=config.ml.test_size,
            random_state=config.ml.random_state,
            stratify=y if len(np.unique(y)) > 1 else None,
        )

        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        # Train
        logger.info("Training RandomForest classifier...")
        self.model.fit(X_train_scaled, y_train)

        # Evaluate
        y_pred = self.model.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)

        # Cross-validation
        cv_scores = cross_val_score(
            self.model, self.scaler.transform(X), y,
            cv=min(5, len(np.unique(y))),
            scoring="accuracy"
        )

        report = classification_report(
            y_test, y_pred,
            target_names=self.label_names,
            output_dict=True,
            zero_division=0,
        )

        # Feature importance
        importances = dict(zip(
            self.feature_names,
            [round(float(x), 4) for x in self.model.feature_importances_]
        ))

        metrics = {
            "accuracy": round(float(accuracy), 4),
            "cv_accuracy_mean": round(float(cv_scores.mean()), 4),
            "cv_accuracy_std": round(float(cv_scores.std()), 4),
            "classification_report": report,
            "feature_importance": importances,
            "training_samples": int(X_train.shape[0]),
            "test_samples": int(X_test.shape[0]),
            "trained_at": datetime.utcnow().isoformat(),
        }

        logger.info(f"Accuracy: {accuracy:.4f}")
        logger.info(f"CV Accuracy: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")
        logger.info(f"Feature importances: {importances}")

        # Save model
        self._save_model(metrics)

        return metrics

    def _save_model(self, metrics: dict):
        """Save model, scaler, and metadata."""
        model_path = os.path.join(self.model_dir, config.ml.place_classifier_path)
        scaler_path = os.path.join(self.model_dir, "place_scaler.joblib")
        meta_path = os.path.join(self.model_dir, "place_classifier_meta.json")

        joblib.dump(self.model, model_path)
        joblib.dump(self.scaler, scaler_path)

        meta = {
            "model_type": "RandomForestClassifier",
            "feature_names": self.feature_names,
            "label_names": self.label_names,
            "metrics": {
                "accuracy": metrics["accuracy"],
                "cv_accuracy": metrics["cv_accuracy_mean"],
            },
            "trained_at": metrics["trained_at"],
        }

        with open(meta_path, "w") as f:
            json.dump(meta, f, indent=2)

        logger.info(f"Model saved to {model_path}")
        logger.info(f"Scaler saved to {scaler_path}")
        logger.info(f"Metadata saved to {meta_path}")

    def predict(self, features: dict) -> dict:
        """
        Predict place type for a single cluster's features.

        Args:
            features: Dict with feature values.

        Returns:
            Dict with predicted label and probabilities.
        """
        feature_values = [features.get(f, 0) for f in self.feature_names]
        X = np.array([feature_values])
        X_scaled = self.scaler.transform(X)

        prediction = self.model.predict(X_scaled)[0]
        probabilities = self.model.predict_proba(X_scaled)[0]

        return {
            "predicted_label": self.label_names[int(prediction)],
            "confidence": round(float(max(probabilities)), 4),
            "probabilities": {
                name: round(float(prob), 4)
                for name, prob in zip(self.label_names, probabilities)
            },
        }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train Place Classifier")
    parser.add_argument("--num-users", type=int, default=20, help="Number of synthetic users")
    args = parser.parse_args()

    trainer = PlaceClassifierTrainer()
    metrics = trainer.train_from_pipeline(num_demo_users=args.num_users)

    print("\n" + "=" * 60)
    print("TRAINING COMPLETE")
    print("=" * 60)
    print(json.dumps(metrics, indent=2, default=str))
