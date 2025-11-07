"""Supervisor module - the brain of the optimization system."""
from datetime import datetime
from typing import Optional
from .models import (
    AdSetState,
    Recommendation,
    RecommendationType,
    AdSetMetrics,
    AdSetStatus
)
from .config import settings
from .facebook_client import FacebookClient


class Supervisor:
    """
    The Supervisor analyzes AdSet performance and makes optimization recommendations.

    Rules:
    - If ROAS >= target_roas (2.3): Increase budget by up to max_budget_increase_percent
    - If ROAS < min_roas_threshold (2.0): Pause the adset
    - If min_roas_threshold <= ROAS < target_roas: Maintain current budget
    """

    def __init__(self, fb_client: FacebookClient):
        """Initialize supervisor with Facebook client."""
        self.fb_client = fb_client
        self.min_roas = settings.min_roas_threshold
        self.target_roas = settings.target_roas
        self.max_budget_increase = settings.max_budget_increase_percent

    def analyze_adset(self, metrics: AdSetMetrics) -> Recommendation:
        """
        Analyze an adset and return a recommendation.

        Args:
            metrics: Current metrics for the adset

        Returns:
            Recommendation object with the suggested action
        """
        roas = metrics.roas
        current_budget = metrics.daily_budget

        # Decision logic
        if roas >= self.target_roas and metrics.status == AdSetStatus.ACTIVE:
            # Performance is excellent - scale up
            increase_percent = min(
                self.max_budget_increase,
                int((roas - self.target_roas) * 20)  # Scale increase with performance
            )
            new_budget = current_budget * (1 + increase_percent / 100)

            return Recommendation(
                adset_id=metrics.adset_id,
                adset_name=metrics.adset_name,
                recommendation_type=RecommendationType.INCREASE_BUDGET,
                current_roas=roas,
                current_budget=current_budget,
                new_budget=new_budget,
                reason=f"ROAS ({roas:.2f}) exceeds target ({self.target_roas}). "
                       f"Increasing budget by {increase_percent}%."
            )

        elif roas < self.min_roas and metrics.status == AdSetStatus.ACTIVE:
            # Performance is poor - pause
            return Recommendation(
                adset_id=metrics.adset_id,
                adset_name=metrics.adset_name,
                recommendation_type=RecommendationType.PAUSE,
                current_roas=roas,
                current_budget=current_budget,
                new_budget=None,
                reason=f"ROAS ({roas:.2f}) is below minimum threshold ({self.min_roas}). "
                       f"Pausing to prevent losses."
            )

        elif roas >= self.min_roas and metrics.status == AdSetStatus.PAUSED:
            # Previously paused but now performing - reactivate
            return Recommendation(
                adset_id=metrics.adset_id,
                adset_name=metrics.adset_name,
                recommendation_type=RecommendationType.REACTIVATE,
                current_roas=roas,
                current_budget=current_budget,
                new_budget=None,
                reason=f"ROAS ({roas:.2f}) recovered above threshold. Reactivating adset."
            )

        else:
            # Performance is acceptable - maintain
            return Recommendation(
                adset_id=metrics.adset_id,
                adset_name=metrics.adset_name,
                recommendation_type=RecommendationType.MAINTAIN,
                current_roas=roas,
                current_budget=current_budget,
                new_budget=None,
                reason=f"ROAS ({roas:.2f}) is within acceptable range. Maintaining current budget."
            )

    def execute_recommendation(self, recommendation: Recommendation) -> bool:
        """
        Execute a recommendation by making API calls to Facebook.

        Args:
            recommendation: The recommendation to execute

        Returns:
            True if successful, False otherwise
        """
        try:
            if recommendation.recommendation_type == RecommendationType.INCREASE_BUDGET:
                return self.fb_client.update_adset_budget(
                    recommendation.adset_id,
                    recommendation.new_budget
                )

            elif recommendation.recommendation_type == RecommendationType.PAUSE:
                return self.fb_client.pause_adset(recommendation.adset_id)

            elif recommendation.recommendation_type == RecommendationType.REACTIVATE:
                return self.fb_client.activate_adset(recommendation.adset_id)

            else:  # MAINTAIN
                return True  # No action needed

        except Exception as e:
            print(f"Error executing recommendation: {e}")
            return False

    def process_adset(self, state: AdSetState) -> Recommendation:
        """
        Process an adset state and return a recommendation.
        This is the main entry point for the supervisor.

        Args:
            state: Current state of the adset

        Returns:
            Recommendation object
        """
        return self.analyze_adset(state.metrics)
