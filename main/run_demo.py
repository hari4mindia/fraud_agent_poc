import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from typing import Dict, Any, List
from utils.config_loader import load_config, Config
from agent.tools import (
    fraud_score_tool, otp_request_tool,
    refund_tool, create_case_tool, approve_tool,
    notify_team_tool, log_to_s3_tool
)
from agent.explainer import generate_dual_explanations

def decide_and_act(txn: Dict[str, Any], cfg: Config) -> Dict[str, Any]:
    trace: List[str] = []
    score, status = fraud_score_tool(txn, cfg)
    if status != "ok" or score is None:
        trace.append(f"fraud_score_tool: {status}. Fallback to ESCALATE.")
        result = create_case_tool(txn)
        decision = "ESCALATE"
        analyst, customer = generate_dual_explanations(txn, 0.0, decision, cfg)
        audit = {
            "txn": mask_txn(txn),
            "score_status": status,
            "decision": decision,
            "action_result": result,
            "explanations": {"analyst": analyst, "customer": customer},
            "trace": trace,
        }
        where = log_to_s3_tool(audit, cfg)
        notify_team_tool(f"[{decision}] {txn.get('txn_id')} | score unavailable. Logged: {where}")
        return {"decision": decision, "log": where, "trace": trace}

    trace.append(f"fraud_score_tool: ok -> {score:.2f}")
    hi, mid = cfg.thresholds.high, cfg.thresholds.medium

    if score >= hi:
        trace.append(f"score >= high ({hi}) → REFUND")
        result = refund_tool(txn)
        decision = "REFUND"
        notify_team_tool(f"[REFUND] {txn.get('txn_id')} score={score:.2f}")
    elif score >= mid:
        trace.append(f"medium ({mid} ≤ {score:.2f} < {hi}) → OTP flow")
        confirmed = otp_request_tool(txn, cfg)
        trace.append(f"OTP result → {confirmed}")
        if confirmed:
            result = approve_tool(txn)
            decision = "APPROVE"
        else:
            result = create_case_tool(txn)
            decision = "ESCALATE"
    else:
        trace.append(f"score < medium ({mid}) → APPROVE")
        result = approve_tool(txn)
        decision = "APPROVE"

    analyst, customer = generate_dual_explanations(txn, score, decision, cfg)
    audit = {
        "txn": mask_txn(txn),
        "score": score,
        "decision": decision,
        "action_result": result,
        "explanations": {"analyst": analyst, "customer": customer},
        "trace": trace,
    }
    where = log_to_s3_tool(audit, cfg)

    # OPTIONAL what-if
    if cfg.demo.what_if:
        audit["what_if"] = {
            "at_0_60": "APPROVE" if score < 0.60 else "OTP/ESCALATE",
            "at_0_90": "REFUND" if score >= 0.90 else ("OTP/ESCALATE" if score >= 0.60 else "APPROVE"),
        }

    return {"decision": decision, "log": where, "trace": trace}

def mask_txn(txn: Dict[str, Any]) -> Dict[str, Any]:
    # compliance: mask obvious PII-like fields for the log
    masked = dict(txn)
    for k in ("card_last4", "account_id", "pan"):
        if k in masked and masked[k]:
            val = str(masked[k])
            masked[k] = f"***{val[-4:]}" if len(val) >= 4 else "***"
    return masked

def sample_transactions() -> List[Dict[str, Any]]:
    return [
        # High risk → REFUND
        {"txn_id": "T-100", "amount": 1200, "merchant": "XStore", "country": "US", "risk_hint": "high"},
        # Medium risk → OTP (set otp_mode in config to yes/no/prompt)
        {"txn_id": "T-200", "amount": 650, "merchant": "Travelly", "country": "IN", "risk_hint": "medium"},
        # Low risk → APPROVE
        {"txn_id": "T-300", "amount": 199, "merchant": "BookBee", "country": "IN"},
    ]

def main():
    cfg = load_config()
    print("Loaded config:", cfg.model_dump())
    txns = sample_transactions()
    for t in txns:
        print(f"\n--- Processing {t['txn_id']} ---")
        out = decide_and_act(t, cfg)
        print(f"Decision: {out['decision']}")
        print(f"Trace: {out['trace']}")
        print(f"Log: {out['log']}")

if __name__ == "__main__":
    main()
