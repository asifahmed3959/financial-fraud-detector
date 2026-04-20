from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from uuid import uuid4
from enum import Enum

class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class Decision(str, Enum):
    CLEAR = "clear"
    MONITOR = "monitor"
    FREEZE = "freeze"
    ESCALATE = "escalate"

class Transaction(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    external_id: str
    user_id: str
    amount: float
    currency: str = "CAD"
    merchant_id: Optional[str] = None
    merchant_name: Optional[str] = None
    merchant_category: Optional[str] = None
    country: str = "CA"
    city: Optional[str] = None
    ip_address: Optional[str] = None
    device_id: Optional[str] = None
    payment_method: str = "card"
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class TriageResult(BaseModel):
    transaction_id: str
    risk_score: float
    risk_level: RiskLevel
    anomaly_flags: list[str]
    requires_investigation: bool
    model_version: str

class InvestigationResult(BaseModel):
    transaction_id: str
    risk_score: float
    risk_level: RiskLevel
    evidence: dict
    reasoning: str
    decision: Decision
    agent_trace: list[dict]
