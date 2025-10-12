import json, time, uuid, pathlib, datetime
from typing import Dict, Any, Tuple, Optional
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from utils.config_loader import Config


# ---------- FRAUD SCORE (SageMaker or mock) ----------
def fraud_score_tool(txn: Dict[str, Any], cfg: Config) -> Tuple[Optional[float], str]:
    """
    Returns (score, status). When offline, generates mock scores deterministically.
    """
    if cfg.sagemaker.enabled:
        try:
            sm = boto3.client("sagemaker-runtime", region_name=cfg.sagemaker.region)
            payload = json.dumps({"features": txn})
            resp = sm.invoke_endpoint(
                EndpointName=cfg.sagemaker.endpoint_name,
                ContentType="application/json",
                Body=payload,
            )
            body = resp["Body"].read().decode("utf-8")
            obj = json.loads(body)
            score = float(obj.get("score"))
            return score, "ok"
        except (BotoCoreError, ClientError, ValueError, KeyError) as e:
            return None, f"unavailable: {e}"
    else:
        # Mock logic for offline testing
        if "mock_score" in txn:
            return float(txn["mock_score"]), "ok"

        amt = float(txn.get("amount", 0))
        hint = (txn.get("risk_hint") or "").lower()

        if hint == "high":
            return 0.95, "ok"
        if hint == "medium":
            return 0.75, "ok"
        if amt >= 900:
            return 0.93, "ok"
        if amt >= 600:
            return 0.72, "ok"
        return 0.20, "ok"


# ---------- OTP REQUEST ----------
def otp_request_tool(txn: Dict[str, Any], cfg: Config) -> bool:
    """
    Simulates customer OTP verification.
      - cfg.demo.otp_mode = 'yes'|'no'|'prompt'
    """
    mode = cfg.demo.otp_mode.lower()
    if mode in ("yes", "no"):
        return mode == "yes"

    while True:
        ans = input(f"[OTP] Confirm txn {txn.get('txn_id')}? (y/n): ").strip().lower()
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False
        print("Please enter y/n.")


# ---------- ACTION TOOLS ----------
def refund_tool(txn: Dict[str, Any], cfg: Config) -> Dict[str, Any]:
    rid = f"rf_{uuid.uuid4().hex[:8]}"
    print(f"💸 Refunded txn {txn.get('txn_id')} | receipt={rid}")
    return {"action": "REFUND", "receipt_id": rid}


def create_case_tool(txn: Dict[str, Any], cfg: Config) -> Dict[str, Any]:
    cid = f"cs_{uuid.uuid4().hex[:8]}"
    print(f"⚠️ Escalated txn {txn.get('txn_id')} | case_id={cid}")
    return {"action": "ESCALATE", "case_id": cid}


def approve_tool(txn: Dict[str, Any], cfg: Config) -> Dict[str, Any]:
    print(f"✅ Approved txn {txn.get('txn_id')}")
    return {"action": "APPROVE", "message": "Transaction approved"}


def notify_team_tool(summary: str, cfg: Optional[Config] = None) -> Dict[str, Any]:
    print(f"[NOTIFY] {summary}")
    return {"notified": True}


# ---------- ENHANCED LOG TO S3 (or local) ----------
def log_to_s3_tool(audit: Dict[str, Any], cfg: Config) -> str:
    """
    Writes a detailed audit JSON either to S3 or local ./logs/<date>/ folder.
    Each log includes agent name, decision, score, txn details, collaboration trace, etc.
    """
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    timestamp = now.isoformat()

    # --- Extract transaction info ---
    txn = audit.get("txn", {})
    txn_id = txn.get("txn_id") or f"tx_{uuid.uuid4().hex[:6]}"

    # --- Build audit payload ---
    audit_record = {
        "timestamp_utc": timestamp,
        "agent_name": audit.get("agent_name", "UnknownAgent"),
        "decision": audit.get("decision", "UNKNOWN"),
        "score": audit.get("score"),
        "raw_llm": audit.get("raw_llm"),
        "txn": {
            "txn_id": txn_id,
            "amount": txn.get("amount"),
            "merchant": txn.get("merchant"),
            "risk_hint": txn.get("risk_hint"),
        },
        "collaboration_trace": audit.get("collaboration_trace")
        or {
            "previous_agent": audit.get("previous_agent"),
            "next_agent": audit.get("next_agent"),
        },
        "trace_id": audit.get("trace_id") or f"tr_{uuid.uuid4().hex[:10]}",
    }

    # --- File naming ---
    date_prefix = now.date().isoformat()
    file_name = f"{txn_id}_{int(time.time())}.json"
    key = f"{cfg.s3.prefix}/{date_prefix}/{file_name}"
    data = json.dumps(audit_record, indent=2)

    # --- Save ---
    if cfg.s3.enabled:
        s3 = boto3.client("s3")
        s3.put_object(Bucket=cfg.s3.bucket, Key=key, Body=data.encode("utf-8"))
        path_str = f"s3://{cfg.s3.bucket}/{key}"
    else:
        outdir = pathlib.Path("logs") / date_prefix
        outdir.mkdir(parents=True, exist_ok=True)
        path = outdir / file_name
        path.write_text(data, encoding="utf-8")
        path_str = str(path)

    # --- Console summary ---
    print(f"""
🧾  LOG SUMMARY
────────────────────────────────────────────
🧠 Agent:        {audit_record['agent_name']}
📊 Decision:     {audit_record['decision']}
💰 Amount:       {txn.get('amount')}
🎯 Score:        {audit_record['score']}
🔁 Collaboration:{audit_record['collaboration_trace']}
🕒 Timestamp:    {timestamp}
💾 Log Path:     {path_str}
────────────────────────────────────────────
""")

    return path_str
