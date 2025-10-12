# agent/lang_tools.py
from langchain.tools import tool
from agent.tools import fraud_score_tool, refund_tool, approve_tool, otp_request_tool, create_case_tool
from utils.config_loader import load_config
CFG = load_config("config/config.yaml")

@tool("get_fraud_score", return_direct=False)
def get_fraud_score(txn: dict) -> str:
    """Get fraud probability score for a transaction."""
    score = fraud_score_tool(txn, CFG)
    return f"Fraud score: {score:.3f}"

@tool("otp_verify", return_direct=False)
def otp_verify(txn: dict) -> str:
    """Request OTP and return verification status."""
    ok = otp_request_tool(txn, CFG)
    return "OTP verified" if ok else "OTP failed"

@tool("approve_txn", return_direct=False)
def approve_txn(txn: dict) -> str:
    """Approve and finalize transaction."""
    approve_tool(txn, CFG)
    return "Approved ✅"

@tool("refund_txn", return_direct=False)
def refund_txn(txn: dict) -> str:
    """Refund the transaction."""
    refund_tool(txn, CFG)
    return "Refund initiated 💸"

@tool("escalate_case", return_direct=False)
def escalate_case(txn: dict) -> str:
    """Escalate suspicious transaction."""
    create_case_tool(txn, CFG)
    return "Escalated for review ⚠️"
