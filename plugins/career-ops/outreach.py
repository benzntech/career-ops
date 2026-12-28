"""Recruiter & Hiring Manager Outreach Generator for Career-Ops with Laya Intelligence."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import CandidateProfile
from .profile_manager import get_default_root, load_profile

logger = logging.getLogger("career_ops.outreach")


class LayaOutreachSelector:
    """Laya Neural Outreach Selector for channel and proof-point hook optimization."""
    _agent = None

    @classmethod
    def get_agent(cls):
        try:
            from .laya_engine import get_laya_agent
            return get_laya_agent()
        except ImportError:
            try:
                from career_ops.laya_engine import get_laya_agent
                return get_laya_agent()
            except ImportError:
                return None

    @classmethod
    def select_channel(cls, recipient_title: Optional[str], company: str, role: str) -> str:
        """Use Laya neural classifier to select optimal outreach channel."""
        agent = cls.get_agent()
        if agent is None or not recipient_title:
            return "linkedin_note"

        q = {
            "channel": {
                "type": "choice",
                "instructions": f"Given recipient title '{recipient_title}' at '{company}' for role '{role}', which outreach channel is most effective?",
                "criteria": {
                    "linkedin_note": "recruiter, talent acquisition, sourcer, HR, or connection request",
                    "linkedin_inmail": "engineering manager, director, VP, tech lead with detailed technical pitch",
                    "cold_email": "founder, co-founder, CEO, CTO, small startup executive"
                }
            }
        }
        try:
            preds = agent.predict(f"Recipient: {recipient_title} at {company}", q)
            chosen = preds.get("answers", {}).get("channel", {}).get("choice")
            if chosen in ["linkedin_note", "linkedin_inmail", "cold_email"]:
                return chosen
        except Exception as exc:
            logger.debug(f"Laya channel selection error: {exc}")
        return "linkedin_note"

    @classmethod
    def select_proof_point(cls, proof_points: List[Any], role: str, company: str) -> Optional[Any]:
        """Use Laya to select the most relevant proof point for the target company/role."""
        agent = cls.get_agent()
        if agent is None or not proof_points or len(proof_points) <= 1:
            return proof_points[0] if proof_points else None

        criteria = {f"pp_{i}": f"{pp.name}: {pp.hero_metric}" for i, pp in enumerate(proof_points)}
        q = {
            "best_proof": {
                "type": "choice",
                "instructions": f"Which project or proof point is most relevant to a candidate applying for '{role}' at '{company}'?",
                "criteria": criteria
            }
        }
        try:
            context = f"Target Role: {role}\nCompany: {company}"
            preds = agent.predict(context, q)
            sel = preds.get("answers", {}).get("best_proof", {}).get("choice")
            if sel and sel.startswith("pp_"):
                idx = int(sel.split("_")[1])
                if 0 <= idx < len(proof_points):
                    return proof_points[idx]
        except Exception as exc:
            logger.debug(f"Laya proof point selection error: {exc}")
        return proof_points[0]


def draft_outreach(
    company: str,
    role: str,
    recipient_name: Optional[str] = None,
    recipient_title: Optional[str] = None,
    channel: str = "auto",  # auto, linkedin_note, linkedin_inmail, cold_email, follow_up
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Draft tailored outreach messages for recruiters or hiring managers with Laya intelligence."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    recip = recipient_name or "Hiring Manager"
    title_context = f" ({recipient_title})" if recipient_title else ""

    # Auto-select channel via Laya if requested
    actual_channel = channel
    if channel == "auto":
        actual_channel = LayaOutreachSelector.select_channel(recipient_title, company, role)

    # Select best proof point via Laya
    best_pp = LayaOutreachSelector.select_proof_point(cand.proof_points, role, company)
    hero_point = best_pp.hero_metric if best_pp else f"hands-on expertise in {', '.join(cand.target_roles[:2])}"

    if actual_channel == "linkedin_note":
        # Under 300 characters for LinkedIn connection request note
        message = (
            f"Hi {recip}, saw the {role} role at {company}. "
            f"I specialize in {cand.target_roles[0] if cand.target_roles else 'software engineering'} with {cand.superpowers[0] if cand.superpowers else 'strong full-stack projects'}. "
            f"Would love to connect and share how I can contribute!"
        )
        if len(message) > 295:
            message = f"Hi {recip}, saw the {role} role at {company}. I have hands-on experience in {cand.target_roles[0]} and built production projects. Would love to connect!"

        return {
            "channel": "LinkedIn Connection Request (<300 chars)",
            "selected_channel": actual_channel,
            "recipient": f"{recip}{title_context}",
            "char_count": len(message),
            "message": message,
            "proof_point_used": best_pp.name if best_pp else "default",
        }

    elif actual_channel == "cold_email":
        subject = f"{cand.full_name} – {role} application & introduction ({company})"
        body = f"""Hi {recip},

I hope this note finds you well.

I recently applied for the {role} position at {company} and wanted to briefly introduce myself. I am a {cand.target_roles[0] if cand.target_roles else 'Software Engineer'} with strong hands-on experience building production web applications.

A few quick highlights from my work:
- 🚀 {hero_point}
- 🛠️ Tech Stack: {', '.join(cand.superpowers[:3]) if cand.superpowers else 'React, Node.js, Express, MongoDB, Java'}
- 🔗 Portfolio & Repositories: {cand.github or cand.portfolio_url or cand.linkedin}

I would welcome the opportunity to discuss how my technical background and problem-solving skills align with the goals of the engineering team at {company}.

My resume is attached for your review. Thank you for your time and consideration!

Best regards,

{cand.full_name}
{cand.email} | {cand.phone}
LinkedIn: {cand.linkedin}
"""
        return {
            "channel": "Cold Email",
            "selected_channel": actual_channel,
            "subject": subject,
            "recipient": f"{recip}{title_context}",
            "body": body,
            "proof_point_used": best_pp.name if best_pp else "default",
        }

    elif actual_channel == "follow_up":
        subject = f"Following up: {role} application – {cand.full_name}"
        body = f"""Hi {recip},

I hope you are having a productive week.

I am following up on my application submitted last week for the {role} opening at {company}. I remain very enthusiastic about the opportunity to contribute to your team.

Please let me know if there are any additional project samples, code repositories, or details I can provide to support my application.

Thank you again for your time and consideration.

Warm regards,

{cand.full_name}
{cand.email} | {cand.phone}
"""
        return {
            "channel": "Application Follow-Up",
            "selected_channel": actual_channel,
            "subject": subject,
            "recipient": f"{recip}{title_context}",
            "body": body,
            "proof_point_used": best_pp.name if best_pp else "default",
        }

    else:  # linkedin_inmail
        subject = f"{role} inquiry – {cand.full_name}"
        body = f"""Hi {recip},

I noticed the {role} opening at {company} and was immediately drawn to the engineering work your team is doing.

As a {cand.target_roles[0] if cand.target_roles else 'developer'}, I recently {hero_point}. My background includes {', '.join(cand.superpowers[:2]) if cand.superpowers else 'scalable full-stack development'}.

I've submitted my application through the portal and wanted to reach out directly. Would you be open to a brief chat or pointing me toward the right contact for this team?

Best regards,

{cand.full_name}
{cand.linkedin}
"""
        return {
            "channel": "LinkedIn InMail",
            "selected_channel": actual_channel,
            "subject": subject,
            "recipient": f"{recip}{title_context}",
            "body": body,
            "proof_point_used": best_pp.name if best_pp else "default",
        }
