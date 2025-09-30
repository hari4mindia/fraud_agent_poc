from typing import Dict, Any, Tuple, List
from utils.config_loader import Config

def _templated_explanations(txn: Dict[str, Any], score: float, decision: str) -> Tuple[str, str]:
    amt = txn.get("amount")
    country = txn.get("country")
    merchant = txn.get("merchant")
    analyst = (
        f"Score={score:.2f}. Decision={decision}. "
        f"Txn ₹{amt} at {merchant} ({country}). "
        "Compared to typical patterns, the model indicates this risk level; "
        "policy thresholds drove the selected action."
    )
    customer = (
        f"We reviewed your ₹{amt} purchase at {merchant}. "
        f"Our checks rated it {('low' if score<0.6 else 'moderate' if score<0.9 else 'high')} risk, "
        f"so we chose to {decision.lower()}. If this wasn’t you, please contact support."
    )
    return analyst, customer

def generate_dual_explanations(txn: Dict[str, Any], score: float, decision: str, cfg: Config) -> Tuple[str, str]:
    if not cfg.hf.enabled:
        return _templated_explanations(txn, score, decision)

    # Hugging Face (small, deterministic-ish)
    try:
        from transformers import pipeline
        prompt = (
            "You are a helpful analyst. Produce TWO short paragraphs:\n"
            "1) Analyst-focused explanation of the decision.\n"
            "2) Customer-friendly explanation.\n"
            f"Transaction: {txn}\n"
            f"Score: {score:.2f}\n"
            f"Decision: {decision}\n"
        )
        gen = pipeline("text2text-generation", model=cfg.hf.model_id)
        out = gen(
            prompt,
            max_new_tokens=cfg.hf.max_new_tokens,
            do_sample=(cfg.hf.temperature > 0),
            temperature=cfg.hf.temperature,
        )[0]["generated_text"].strip()

        # naive split (ok for demo)
        parts = [p.strip() for p in out.split("\n") if p.strip()]
        if len(parts) >= 2:
            return parts[0], parts[1]
        return out, out
    except Exception:
        # fallback to templates
        return _templated_explanations(txn, score, decision)
