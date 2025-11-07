"""Pydantic models for data validation and serialization."""
from pydantic import BaseModel, Field
from typing import Optional, List, Literal
from datetime import datetime
from enum import Enum


class AdSetStatus(str, Enum):
    """AdSet status enum."""
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    DELETED = "DELETED"
    ARCHIVED = "ARCHIVED"


class ActionType(str, Enum):
    """Action types for dashboard commands."""
    PAUSE = "PAUSE"
    ACTIVATE = "ACTIVATE"
    INCREASE_BUDGET_PERCENT = "INCREASE_BUDGET_PERCENT"
    SET_BUDGET = "SET_BUDGET"


class AdSetMetrics(BaseModel):
    """Metrics for an AdSet."""
    adset_id: str
    adset_name: str
    campaign_id: str
    campaign_name: str
    status: AdSetStatus
    daily_budget: float
    spend: float = 0.0
    revenue: float = 0.0
    roas: float = 0.0
    cpa: float = 0.0
    conversions: int = 0
    impressions: int = 0
    clicks: int = 0
    ctr: float = 0.0
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class AdSetState(BaseModel):
    """Complete state of an AdSet with historical data."""
    metrics: AdSetMetrics
    performance_history: List[dict] = []
    last_action: Optional[str] = None
    last_action_timestamp: Optional[datetime] = None


class RecommendationType(str, Enum):
    """Types of recommendations the supervisor can make."""
    INCREASE_BUDGET = "INCREASE_BUDGET"
    PAUSE = "PAUSE"
    MAINTAIN = "MAINTAIN"
    REACTIVATE = "REACTIVATE"


class Recommendation(BaseModel):
    """A recommendation from the supervisor."""
    adset_id: str
    adset_name: str
    recommendation_type: RecommendationType
    current_roas: float
    current_budget: float
    new_budget: Optional[float] = None
    reason: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        use_enum_values = True


class ActionPayload(BaseModel):
    """Payload for dashboard actions."""
    action: ActionType
    adset_ids: List[str]
    value: Optional[float] = None


class DashboardData(BaseModel):
    """Data structure for dashboard."""
    adsets: List[AdSetMetrics]
    total_spend: float
    total_revenue: float
    average_roas: float
    active_adsets: int
    paused_adsets: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)
