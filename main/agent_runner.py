# ============================================================
#  main/agent_runner.py  —  Phase-2 Agentic AI (Local Demo)
# ============================================================
from transformers import pipeline
from agent.tools import (
    fraud_score_tool,
    refund_tool,
    approve_tool,
    otp_request_tool,
    log_to_s3_tool,
)
from utils.config_loader import load_config
from colorama import Fore, Style
from datetime import datetime, timezone

# ------------------------------------------------------------
#  Load model + config globally  ✅
# ------------------------------------------------------------
print("🚀 Loading local model... (first run only)")
pipe = pipeline("text-generation", model="google/flan-t5-base")  # now global
print("✅ Model ready!\n")

CFG = load_config("config/config.yaml")


# ------------------------------------------------------------
#  Escalation Agent
# ------------------------------------------------------------
def escalation_agent(txn: dict):
    """Secondary agent that reviews escalated transactions and logs outcome."""
    prompt = (
        f"You are EscalationAgent_v2. "
        f"Transaction: {txn}\n"
        "Re-evaluate this transaction and choose either APPROVE or REFUND only. "
        "Respond with one keyword."
    )

    llm_out = pipe(prompt)[0]["generated_text"].strip().upper()

    if "REFUND" in llm_out:
        refund_tool(txn, CFG)
        decision, color, emoji = "REFUND", Fore.RED, "💸"
    else:
        approve_tool(txn, CFG)
        decision, color, emoji = "APPROVE", Fore.GREEN, "✅"

    print(color + f"{emoji} EscalationAgent Decision: {decision}" + Style.RESET_ALL)

    # 🧾 --- Log audit for escalation agent ---
    audit = {
        "agent_name": "EscalationAgent_v2",
        "decision": decision,
        "score": txn.get("fraud_score"),  # optional if you want to carry forward
        "txn": txn,
        "raw_llm": llm_out,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "previous_agent": "FraudAgent_v1",
    }

    log_path = log_to_s3_tool(audit, CFG)
    print(Fore.CYAN + f"🧾 Escalation log saved to: {log_path}" + Style.RESET_ALL)

    return {
        "agent_name": "EscalationAgent_v2",
        "decision": decision,
        "raw_llm": llm_out,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }



# ------------------------------------------------------------
#  Core Fraud-Decision Agent
# ------------------------------------------------------------
def run_agent(txn: dict, agent_name: str = "FraudAgent_v1"):
    """Main fraud decision agent with collaboration trigger and audit logging."""
    score = fraud_score_tool(txn, CFG)
    if isinstance(score, tuple):
        score = score[0]  # ensure float

    high, medium = CFG.thresholds.high, CFG.thresholds.medium

    prompt = (
        f"You are {agent_name}. Transaction: {txn}\n"
        f"Fraud score = {score:.2f}. "
        "Decide whether to APPROVE, REFUND, OTP, or ESCALATE. Respond with one keyword."
    )
    llm_out = pipe(prompt)[0]["generated_text"].strip().upper()

    # 🧪 Force escalation for testing medium-score scenarios
    if 0.6 <= score <= 0.8:
        print(Fore.YELLOW + "🤝 Force escalation for medium score test..." + Style.RESET_ALL)
        result = escalation_agent(txn)
        decision, color, emoji = f"ESCALATE→{result['decision']}", Fore.YELLOW, "⚠️"
    elif "REFUND" in llm_out or score >= high:
        refund_tool(txn, CFG)
        decision, color, emoji = "REFUND", Fore.RED, "💸"
    elif "OTP" in llm_out or medium <= score < high:
        ok = otp_request_tool(txn, CFG)
        if ok:
            approve_tool(txn, CFG)
            decision, color, emoji = "APPROVE", Fore.GREEN, "✅"
        else:
            print(Fore.YELLOW + "🤝 Escalating to EscalationAgent..." + Style.RESET_ALL)
            result = escalation_agent(txn)
            decision, color, emoji = f"ESCALATE→{result['decision']}", Fore.YELLOW, "⚠️"
    elif "ESCALATE" in llm_out:
        print(Fore.YELLOW + "🤝 Escalating to EscalationAgent..." + Style.RESET_ALL)
        result = escalation_agent(txn)
        decision, color, emoji = f"ESCALATE→{result['decision']}", Fore.YELLOW, "⚠️"
    else:
        approve_tool(txn, CFG)
        decision, color, emoji = "APPROVE", Fore.GREEN, "✅"

    print(color + f"{emoji} {agent_name} Decision: {decision}" + Style.RESET_ALL)

    # 🧾 Save audit log
    audit = {
        "agent_name": agent_name,
        "decision": decision,
        "score": score,
        "txn": txn,
        "raw_llm": llm_out,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    log_path = log_to_s3_tool(audit, CFG)
    print(Fore.CYAN + f"🧾 Log saved to: {log_path}" + Style.RESET_ALL)
    return audit


# ------------------------------------------------------------
#  Interactive Console Loop
# ------------------------------------------------------------
if __name__ == "__main__":
    while True:
        amt = input("Enter amount (or x to exit): ").strip()
        if not amt:
            continue
        if amt.lower() in {"x", "exit", "q"}:
            break
        try:
            amt_val = float(amt)
        except ValueError:
            print("⚠️  Please enter a valid number.")
            continue

        txn = {
            "txn_id": f"TXN_{amt}",
            "amount": amt_val,
            "merchant": "DemoStore",
            "risk_hint": "repeat_charge",
        }

        result = run_agent(txn)
        print(result)
        print("-" * 40)
