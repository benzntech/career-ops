import os
import json
import re
import urllib.request
from pathlib import Path

def _get_hermes_provider_config():
    """Extract Hermes configured provider base_url, api_key, and active model."""
    hermes_home = Path(os.path.expanduser("~/.hermes"))
    config_file = hermes_home / "config.yaml"
    base_url = os.getenv("OMNIROUTE_URL", "http://127.0.0.1:20128/v1")
    if base_url.endswith("/chat/completions"):
        base_url = base_url[:-len("/chat/completions")]
    api_key = os.getenv("OMNIROUTE_API_KEY", "sk-367f1899ae237355-341289-092cefcb")
    model = os.getenv("HERMES_MODEL", "antigravity/gemini-3-flash")

    if config_file.exists():
        try:
            import yaml
            with open(config_file, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            model_cfg = cfg.get("model", {})
            if isinstance(model_cfg, dict):
                base_url = os.getenv("OMNIROUTE_URL", model_cfg.get("base_url", base_url))
                if base_url.endswith("/chat/completions"):
                    base_url = base_url[:-len("/chat/completions")]
                api_key = os.getenv("OMNIROUTE_API_KEY", model_cfg.get("api_key", api_key))
                model = os.getenv("HERMES_MODEL", model_cfg.get("default", model_cfg.get("model", model)))
        except Exception:
            pass

    return base_url.rstrip("/"), api_key, model

def generate_fit_score(role: str, company: str, url: str, notes: str) -> dict:
    prompt = f"""
    You are an expert tech recruiter evaluating a job lead for your candidate, "Benson KB", who has 9+ years of Solidity, Web3, and Architecture experience.
    
    Job Role: {role}
    Company: {company}
    URL/Context: {url}
    Notes: {notes}

    Respond ONLY in raw JSON format with two keys:
    - "score": integer 1-100 (where 100 is a perfect Web3/Solidity/Enterprise architect fit, and < 40 is junior/unrelated roles)
    - "fit_tier": string ("A" if score >= 85, "B" if score >= 60, "C" if score < 60)
    """

    base_url, api_key, configured_model = _get_hermes_provider_config()
    chat_url = f"{base_url}/chat/completions"

    # Candidate models in priority order: Hermes default model first, then fast fallbacks
    candidate_models = [configured_model]
    for fallback in ["antigravity/gemini-3-flash", "simple"]:
        if fallback not in candidate_models:
            candidate_models.append(fallback)

    for model_name in candidate_models:
        try:
            payload = {
                "model": model_name,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1
            }

            req = urllib.request.Request(
                chat_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
            )

            with urllib.request.urlopen(req, timeout=25) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                content = res.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                match = re.search(r"```(?:json)?\s*(.*?)\s*```", content, re.DOTALL)
                if match:
                    content = match.group(1).strip()
                data = json.loads(content)
                return {
                    "score": str(data.get("score", 70)),
                    "fit_tier": data.get("fit_tier", "B")
                }
        except Exception as e:
            print(f"[Hermes Provider] Model '{model_name}' scoring failed ({e}), attempting next option...")

    # Safe deterministic default when network/provider is unreachable (never spawn agy CLI)
    print("[Hermes Provider] All provider models failed; using default baseline fit.")
    return {"score": "70", "fit_tier": "B"}


