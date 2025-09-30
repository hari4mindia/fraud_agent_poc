import json, os, sys, time, uuid, pathlib, datetime
from typing import Dict, Any, Tuple, List, Optional
import boto3
from botocore.exceptions import BotoCoreError, ClientError

from utils.config_loader import Config

# ---------- FRAUD SCORE (SageMaker or mock) ----------
def fraud_score_tool(txn: Dict[str, Any], cfg: Config) -> Tuple[Optional[float], str]:
    """
    Returns (score, status). status is "ok" or a reason like "unavailable".
    When sagemaker.enabled=false, returns a deterministic mock score:
      - txn.get('mock_score') if provided
      - else bucket by amount/risk_hint
    """
    if cfg.sagemaker.enabled:
        try:
            sm = boto3.client("sagemaker-runtime", region_name=cfg.sagemaker.region)
            payload = json.dumps({"features": txn})  # keep tabular small
            resp = sm.invoke_endpoint(
                EndpointName=cfg.sagemaker.endpoint_name,
                ContentType="application/json",
                Body=payload,
            )
            body = resp["Body"].read().decode("utf-8")
            obj = json.loads(body)
            # Expect obj like {"score": 0.73}
            score = float(obj.get("score"))
            return score, "ok"
        except (BotoCoreError, ClientError, ValueError, KeyError) as e:
            return None, f"unavailable: {e}"
    else:
        # mock logic for instant demos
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

# ---------- OTP REQUEST (prompt or forced) ----------
def otp_request_tool(txn: Dict[str, Any], cfg: Config) -> bool:
    """
    Simulates customer confirmation:
      - cfg.demo.otp_mode == "yes" | "no" for deterministic runs
      - "prompt" asks via CLI (Y/N)
    """
    mode = cfg.demo.otp_mode.lower()
    if mode in ("yes", "no"):
        return mode == "yes"
    # prompt
    while True:
        ans = input(f"[OTP] Confirm txn {txn.get('txn_id')}? (y/n): ").strip().lower()
        if ans in ("y", "yes"): return True
        if ans in ("n", "no"): return False
        print("Please enter y/n.")

# ---------- ACTION TOOLS (stubs with receipts) ----------
def refund_tool(txn: Dict[str, Any]) -> Dict[str, Any]:
    return {"action": "REFUND", "receipt_id": f"rf_{uuid.uuid4().hex[:8]}"}

def create_case_tool(txn: Dict[str, Any]) -> Dict[str, Any]:
    return {"action": "ESCALATE", "case_id": f"cs_{uuid.uuid4().hex[:8]}"}

def approve_tool(txn: Dict[str, Any]) -> Dict[str, Any]:
    return {"action": "APPROVE", "message": "Transaction approved"}

def notify_team_tool(summary: str) -> Dict[str, Any]:
    # stub: you could integrate Slack/email here
    print(f"[NOTIFY] {summary}")
    return {"notified": True}

# ---------- LOG TO S3 (or local) ----------
def log_to_s3_tool(audit: Dict[str, Any], cfg: Config) -> str:
    """
    Writes audit JSON to S3 if enabled, else to ./logs/
    Returns the key or local path written.
    """
    # ensure timestamp & id
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    audit.setdefault("timestamp_utc", now)
    txn_id = audit.get("txn", {}).get("txn_id") or f"tx_{uuid.uuid4().hex[:6]}"

    date_prefix = datetime.datetime.utcnow().date().isoformat()
    key = f"{cfg.s3.prefix}/{date_prefix}/{txn_id}_{int(time.time())}.json"

    data = json.dumps(audit, indent=2)

    if cfg.s3.enabled:
        s3 = boto3.client("s3")
        s3.put_object(Bucket=cfg.s3.bucket, Key=key, Body=data.encode("utf-8"))
        return f"s3://{cfg.s3.bucket}/{key}"
    else:
        outdir = pathlib.Path("logs") / date_prefix
        outdir.mkdir(parents=True, exist_ok=True)
        path = outdir / f"{txn_id}_{int(time.time())}.json"
        path.write_text(data, encoding="utf-8")
        return str(path)
