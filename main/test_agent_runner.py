from main.agent_runner import run_agent
from colorama import Fore, Style

# Example transaction
txn = {
    "txn_id": "TXN001",
    "amount": 2499.0,
    "merchant": "TechBazaar",
    "risk_hint": "repeat_charge"
}

result = run_agent(txn)

# Print agent response
print("\n=== Agent Result ===")
print(result)

# Show pretty colored summary
if "refund" in result.lower():
    print(Fore.RED + "💸 Refund Initiated" + Style.RESET_ALL)
elif "approve" in result.lower():
    print(Fore.GREEN + "✅ Approved" + Style.RESET_ALL)
elif "escalate" in result.lower():
    print(Fore.YELLOW + "⚠️ Escalated for Review" + Style.RESET_ALL)
else:
    print(Fore.CYAN + "🤔 Outcome unclear" + Style.RESET_ALL)
