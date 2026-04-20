from typing import TypedDict, Annotated, Optional
from langgraph.graph.message import add_messages

class InvestigationState(TypedDict):
    messages: Annotated[list, add_messages]
    transaction: dict
    risk_score: float
    anomaly_flags: list[str]
    evidence: dict
    decision: Optional[str]
    reasoning: Optional[str]
    agent_trace: list[dict]
