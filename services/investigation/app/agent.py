import os, json, logging
from datetime import datetime
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from .state import InvestigationState
from .tools import TOOLS

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

SYSTEM_PROMPT = """You are ATLAS, an expert financial compliance investigator AI.

You investigate flagged transactions to determine if they represent fraud, money laundering, or legitimate activity.

You have access to these tools:
- get_user_transaction_history: Pull the user's recent transaction history
- check_transaction_velocity: Check how many transactions this user made recently
- get_geo_risk_assessment: Assess the risk level of a country
- get_user_account_info: Get account age, KYC status, prior flags

INVESTIGATION PROCESS:
1. Always start by getting user account info and transaction history
2. Check velocity if the transaction seems rushed or high-frequency
3. Check geo risk if country is not CA/US
4. Synthesize all evidence into a clear decision

DECISION OPTIONS:
- CLEAR: No significant risk, process normally
- MONITOR: Low risk but worth watching — log and continue
- FREEZE: High risk — suspend transaction pending human review
- ESCALATE: Critical risk — immediately alert compliance officer

Be thorough. Check multiple data points before deciding.
Always explain your reasoning clearly — a compliance officer must be able to audit it."""

def build_agent():
    llm = ChatAnthropic(
        model="claude-opus-4-5",
        api_key=ANTHROPIC_API_KEY,
        temperature=0,
    ).bind_tools(TOOLS)

    tool_node = ToolNode(TOOLS)

    def should_continue(state: InvestigationState):
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
            return "tools"
        return "finalize"

    def investigator(state: InvestigationState):
        tx = state["transaction"]
        messages = state["messages"]

        if not messages:
            prompt = f"""Investigate this flagged transaction:

Transaction ID: {tx.get('external_id')}
User ID:        {tx.get('user_id')}
Amount:         ${tx.get('amount')} {tx.get('currency','CAD')}
Merchant:       {tx.get('merchant_name','Unknown')} ({tx.get('merchant_category','Unknown')})
Country:        {tx.get('country','Unknown')} / {tx.get('city','Unknown')}
IP Address:     {tx.get('ip_address','Unknown')}
Timestamp:      {tx.get('timestamp','Unknown')}
Risk Score:     {state.get('risk_score', 0):.3f}
Anomaly Flags:  {', '.join(state.get('anomaly_flags', [])) or 'none'}

Use your tools to investigate. Gather evidence, then make a decision."""
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]

        response = llm.invoke(messages)

        trace_entry = {
            "step": len(state.get("agent_trace", [])) + 1,
            "timestamp": datetime.utcnow().isoformat(),
            "type": "llm_response",
            "tool_calls": [tc["name"] for tc in (response.tool_calls or [])],
        }

        return {
            "messages": messages + [response],
            "agent_trace": state.get("agent_trace", []) + [trace_entry],
        }

    def finalize(state: InvestigationState):
        last = state["messages"][-1]
        content = last.content if hasattr(last, "content") else str(last)

        decision = "MONITOR"
        for d in ["ESCALATE", "FREEZE", "CLEAR", "MONITOR"]:
            if d in content.upper():
                decision = d
                break

        return {
            "decision": decision,
            "reasoning": content,
            "evidence": {
                "tool_calls_made": len([
                    t for t in state.get("agent_trace", [])
                    if t.get("tool_calls")
                ]),
                "investigation_steps": len(state.get("agent_trace", [])),
            }
        }

    graph = StateGraph(InvestigationState)
    graph.add_node("investigator", investigator)
    graph.add_node("tools", tool_node)
    graph.add_node("finalize", finalize)

    graph.set_entry_point("investigator")
    graph.add_conditional_edges("investigator", should_continue, {
        "tools": "tools",
        "finalize": "finalize",
    })
    graph.add_edge("tools", "investigator")
    graph.add_edge("finalize", END)

    return graph.compile()

agent = build_agent()

def investigate(transaction: dict, triage: dict) -> dict:
    result = agent.invoke({
        "messages": [],
        "transaction": transaction,
        "risk_score": triage.get("risk_score", 0),
        "anomaly_flags": triage.get("anomaly_flags", []),
        "evidence": {},
        "decision": None,
        "reasoning": None,
        "agent_trace": [],
    })
    return {
        "transaction_id": transaction.get("external_id"),
        "user_id": transaction.get("user_id"),
        "decision": result["decision"],
        "reasoning": result["reasoning"],
        "risk_score": triage.get("risk_score"),
        "risk_level": triage.get("risk_level"),
        "anomaly_flags": triage.get("anomaly_flags"),
        "evidence": result["evidence"],
        "agent_trace": result["agent_trace"],
        "investigated_at": datetime.utcnow().isoformat(),
    }
