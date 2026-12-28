import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from .profile_manager import get_default_root, load_profile

logger = logging.getLogger(__name__)

def get_laya_agent() -> Any:
    try:
        from .laya_engine import get_laya_agent as _get_agent
        return _get_agent()
    except ImportError:
        return None

def draft_outreach(
    company: str,
    role: str,
    recipient_name: Optional[str] = None,
    recipient_title: Optional[str] = None,
    channel: str = "linkedin_note",
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Draft tailored B2B pilot project pitches targeting current market conditions."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)
    recip = recipient_name or "Hiring Manager"
    
    # Clean up footer fields for anonymous profiles
    contact_line = cand.email
    if cand.phone:
        contact_line += f" | {cand.phone}"
    
    linkedin_line = f"LinkedIn: {cand.linkedin}" if cand.linkedin else ""
    footer = f"{cand.full_name}\n{contact_line}\n{linkedin_line}".strip()

    if channel == "linkedin_note":
        # B2B Pitch: Small Pilot Project for LinkedIn (<300 chars)
        message = (
            f"Hi {recip}, saw {company} is hiring a {role}. "
            f"Instead of a long hiring cycle, our Web3/AI agency can deploy an engineering pod next week for a small, risk-free sprint. "
            f"Would love to connect!"
        )
        return {
            "channel": "LinkedIn Connection Request (<300 chars)",
            "selected_channel": channel,
            "recipient": recip,
            "char_count": len(message),
            "message": message[:299],
            "proof_point_used": "Market Condition Pilot Pitch",
        }

    elif channel == "cold_email" or channel == "linkedin_inmail":
        subject = f"Skip the hiring delay for the {role} role at {company}"
        body = f"""Hi {recip},

I noticed you're currently trying to hire a {role} at {company}.

Right now, hiring senior full-time engineering talent means fighting the market, paying premium salaries, and risking a 3-month onboarding delay. 

We run a specialized Web3 & AI IT agency. Instead of waiting, my team can deploy an experienced engineering pod for you next week. 

We start with a 2-week, low-risk MVP sprint (e.g. a quick architecture audit, smart contract proof of concept, or RAG pipeline integration). If you don't love the speed and quality we deliver, we walk away. If you do, we scale it to production.

Would you be open to a quick 10-minute chat this week to explore a sprint scope?

Best regards,

{footer}
"""
        return {
            "channel": channel,
            "selected_channel": channel,
            "subject": subject,
            "recipient": recip,
            "body": body.strip(),
            "proof_point_used": "Market Condition Pilot Pitch",
        }
    
    return {"error": "Invalid channel"}

