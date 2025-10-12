# main/agent_runner.py
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM, pipeline
from agent.tools import fraud_score_tool, otp_request_tool, approve_tool, refund_tool, create_case_tool, log_to_s3_tool 
from utils.config_loader import load_config
from colorama import Fore, Style
from datetime import datetime
from datetime import datetime, timezone
CFG = load_config("config/config.yaml")

# --------- Shared model loader (for both agents) ----------
print("🚀 Loading local model... (first run only)")
model_name = "google/flan-t5-small"
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
pipe = pipeline("text2text-generation", model=model, tokenizer=tokenizer, max_new_tokens=128)
print("✅ Model ready! Type transactions below...\n")


# ---------- Core base agent ----------
def run_agent(txn: dict, agent_name: str = "FraudAgent_v1"):
    """Main fraud decision agent with collaboration trigger."""
    score = fraud_score_tool(txn, CFG)
    if isinstance(score, tuple):
        score = score[0]  # ensure float ✅

    high = CFG.thresholds.high
    medium = CFG.thresholds.medium

    prompt = (
        f"You are {agent_name}. "
        f"Transaction: {txn}\n"
        f"Fraud score = {score:.2f}. "
        "Decide whether to APPROVE, REFUND, OTP, or ESCALATE. "
        "Respond with only one keyword."
    )
    llm_out = pipe(prompt)[0]["generated_text"].strip().upper()

    # 🧪 Force escalation for testing medium-score scenarios
    if 0.6 <= score <= 0.8:
        print(Fore.YELLOW + "🤝 Force escalation for medium score test..." + Style.RESET_ALL)
        result = escalation_agent(txn)
        decision = f"ESCALATE→{result['decision']}"
        color, emoji = Fore.YELLOW, "⚠️"
        print(color + f"{emoji} {agent_name} Decision: {decision}" + Style.RESET_ALL)
        return {
            "agent_name": agent_name,
            "decision": decision,
            "score": score,
            "raw_llm": "FORCED_ESCALATE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ---------- Standard decision logic ----------
    if "REFUND" in llm_out or score >= high:
        refund_tool(txn, CFG)
        decision = "REFUND"
        color, emoji = Fore.RED, "💸"

    elif "OTP" in llm_out or medium <= score < high:
        ok = otp_request_tool(txn, CFG)
        if ok:
            approve_tool(txn, CFG)
            decision = "APPROVE"
            color, emoji = Fore.GREEN, "✅"
        else:
            print(Fore.YELLOW + "🤝 Escalating to EscalationAgent..." + Style.RESET_ALL)
            result = escalation_agent(txn)
            decision = f"ESCALATE→{result['decision']}"
            color, emoji = Fore.YELLOW, "⚠️"

    elif "ESCALATE" in llm_out:
        print(Fore.YELLOW + "🤝 Escalating to EscalationAgent..." + Style.RESET_ALL)
        result = escalation_agent(txn)
        decision = f"ESCALATE→{result['decision']}"
        color, emoji = Fore.YELLOW, "⚠️"

    else:
        approve_tool(txn, CFG)
        decision = "APPROVE"
        color, emoji = Fore.GREEN, "✅"

    # ---------- Console + return ----------
    print(color + f"{emoji} {agent_name} Decision: {decision}" + Style.RESET_ALL)
    return {
        "agent_name": agent_name,
        "decision": decision,
        "score": score,
        "raw_llm": llm_out,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

# ---------- Escalation agent ----------
def escalation_agent(txn: dict):
    """Secondary agent that reviews escalated transactions."""
    prompt = (
        f"You are EscalationAgent_v2. "
        f"Transaction: {txn}\n"
        "Re-evaluate this transaction and choose either APPROVE or REFUND only. "
        "Respond with one keyword."
    )
    llm_out = pipe(prompt)[0]["generated_text"].strip().upper()
    if "REFUND" in llm_out:
        refund_tool(txn, CFG)
        decision = "REFUND"
        color, emoji = Fore.RED, "💸"
    else:
        approve_tool(txn, CFG)
        decision = "APPROVE"
        color, emoji = Fore.GREEN, "✅"

    print(color + f"{emoji} EscalationAgent Decision: {decision}" + Style.RESET_ALL)
    return {
        "agent_name": "EscalationAgent_v2",
        "decision": decision,
        "raw_llm": llm_out,
        "timestamp": datetime.utcnow().isoformat(),
    }


# ---------- Interactive console ----------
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
