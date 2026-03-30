import pandas as pd
import numpy as np
from typing import List, Dict, Any, Tuple
from ..core.schemas import RiskInput, RiskLevel, RiskFactor, RecommendationAction

class RiskScorer:
    """
    Core engine for server-side risk evaluation.
    Performs feature engineering and rule/ML-based scoring.
    """
    def __init__(self):
        # Simulated model weights
        self.weights = {
            "policy_match": 0.4,
            "duration_gap": 0.3,
            "treatment_compliance": 0.2,
            "evidence_completeness": 0.1
        }

    def derive_features(self, input_data: RiskInput) -> Dict[str, float]:
        """Feature engineering using Pandas/NumPy context."""
        df = pd.DataFrame([{
            "policy_match_rate": input_data.policy_match_count / (input_data.policy_match_count + input_data.policy_fail_count + 1e-9),
            "illness_duration": input_data.illness_duration_days,
            "evidence_length": len(input_data.clinical_evidence),
            "treatment_count": len(input_data.treatment_history)
        }])
        
        # Derive specific features
        # 1. Evidence Completeness Score (normalized)
        df["evidence_completeness"] = np.clip(df["evidence_length"] / 500, 0, 1)

        # 2. Duration Gap (relative to 90 days default)
        df["duration_gap"] = np.clip(df["illness_duration"] / 90, 0, 1)
        
        # 3. Policy Compliance (from upstream agents)
        df["policy_compliance"] = df["policy_match_rate"]

        # 4. Treatment Compliance
        df["treatment_compliance"] = np.clip(df["treatment_count"] / 3, 0, 1)

        return df.iloc[0].to_dict()

    def calculate_score(self, features: Dict[str, float]) -> Tuple[float, RiskLevel, List[RiskFactor]]:
        """
        Synthesizes features into an approval probability and risk level.
        In a production-grade system, this would call into a loaded XGBoost binary (.bst/.json).
        """
        score = (
            features["policy_compliance"] * self.weights["policy_match"] +
            features["duration_gap"] * self.weights["duration_gap"] +
            features["treatment_compliance"] * self.weights["treatment_compliance"] +
            features["evidence_completeness"] * self.weights["evidence_completeness"]
        )
        
        # Probability 0-1.0
        probability = float(np.clip(score + 0.1, 0, 1)) # Add slight baseline
        
        # Risk classification
        risk_level = RiskLevel.LOW
        if probability < 0.4:
            risk_level = RiskLevel.HIGH
        elif probability < 0.7:
             risk_level = RiskLevel.MEDIUM

        # Identify factors
        factors = []
        if features["duration_gap"] < 0.5:
            factors.append(RiskFactor(factor_name="Insufficient Duration", impact="Negative", description="Illness duration is significantly below standard policy thresholds."))
        if features["policy_compliance"] < 0.3:
            factors.append(RiskFactor(factor_name="Low Policy Match", impact="Negative", description="Request is missing several mandatory policy criteria."))
        if features["treatment_compliance"] >= 0.7:
             factors.append(RiskFactor(factor_name="Prior Treatment History", impact="Positive", description="Comprehensive prior conservative treatment attempts documented."))

        return probability, risk_level, factors
