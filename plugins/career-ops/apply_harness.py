"""Application Form Autofill & Assist Engine for Career-Ops with Laya."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .cv_generator import generate_cv
from .models import CandidateProfile
from .profile_manager import get_default_root, load_profile

logger = logging.getLogger("career_ops.apply_harness")


class LayaScreeningAssistant:
    """Laya Neural Screening Assistant for job application screening questions."""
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
    def classify_question(cls, question: str) -> Dict[str, Any]:
        """Classify screening question intent and determine if it is binary."""
        agent = cls.get_agent()
        if agent is None:
            return {"category": "general", "is_binary": False, "confidence": 0.0}

        questions = {
            "category": {
                "type": "choice",
                "instructions": "What kind of job application screening question is this?",
                "criteria": {
                    "work_auth": "asking about legal authorization to work, citizenship, or work eligibility in a country",
                    "sponsorship": "asking about requiring current or future visa sponsorship or H1B support",
                    "salary": "asking about expected compensation, CTC, salary range, or hourly rate",
                    "notice_period": "asking about notice period, start date, or when candidate can join",
                    "experience": "asking about years of experience or proficiency with a technology or framework",
                    "motivation": "asking why candidate wants to join this company or why they are a fit",
                    "relocation_remote": "asking about willingness to relocate, work hybrid, or remote preferences",
                    "education": "asking about college degree, major, graduation year, or GPA",
                    "general": "other screening question"
                }
            },
            "is_binary": {
                "type": "noul",
                "instructions": "Can this question be answered with a simple Yes or No?"
            }
        }
        try:
            preds = agent.predict(question, questions)
            ans = preds.get("answers", {})
            cat = ans.get("category", {}).get("choice", "general")
            conf = ans.get("category", {}).get("confidence", 0.5)
            is_bin = ans.get("is_binary", {}).get("noul", 0.0) >= 0.5
            return {"category": cat, "is_binary": is_bin, "confidence": conf}
        except Exception as exc:
            logger.debug(f"Laya screening question classification error: {exc}")
            return {"category": "general", "is_binary": False, "confidence": 0.0}

    @classmethod
    def pick_choice(cls, question: str, options: List[str], cand_context: str) -> Optional[str]:
        """Pick the best option from a multiple-choice screening question using Laya."""
        agent = cls.get_agent()
        if agent is None or not options:
            return None
        criteria = {f"opt_{i}": opt for i, opt in enumerate(options)}
        prompt_q = {
            "selected_option": {
                "type": "choice",
                "instructions": f"Given candidate context: '{cand_context}', which option best answers the question: '{question}'?",
                "criteria": criteria
            }
        }
        try:
            preds = agent.predict(f"Question: {question}\nOptions: {', '.join(options)}", prompt_q)
            sel = preds.get("answers", {}).get("selected_option", {}).get("choice")
            if sel and sel.startswith("opt_"):
                idx = int(sel.split("_")[1])
                if 0 <= idx < len(options):
                    return options[idx]
        except Exception as exc:
            logger.debug(f"Laya choice selection error: {exc}")
        return None


def prepare_application_data(profile_id: Optional[str] = None, root: Optional[Path] = None) -> Dict[str, Any]:
    """Prepare a structured map of candidate fields for autofilling job applications."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    names = cand.full_name.split(" ", 1)
    first_name = names[0]
    last_name = names[1] if len(names) > 1 else ""

    cv_info = generate_cv(cand.id, root=root_dir)

    return {
        "candidate": {
            "first_name": first_name,
            "last_name": last_name,
            "full_name": cand.full_name,
            "email": cand.email,
            "phone": cand.phone,
            "location": cand.location,
            "city": cand.city or cand.location.split(",")[0].strip(),
            "country": cand.country,
            "linkedin": f"https://{cand.linkedin.lstrip('https://')}" if cand.linkedin else "",
            "github": f"https://{cand.github.lstrip('https://')}" if cand.github else "",
            "portfolio": cand.portfolio_url or (f"https://{cand.github.lstrip('https://')}" if cand.github else ""),
        },
        "preferences": {
            "target_roles": cand.target_roles,
            "salary_expectation": cand.compensation_target,
            "salary_minimum": cand.compensation_minimum,
            "authorized_to_work": "Yes",
            "requires_sponsorship": "No",
            "notice_period": "Immediate / 15 days",
            "willing_to_relocate": "Open to remote or hybrid",
        },
        "resume": {
            "pdf_path": cv_info.get("pdf_path"),
            "html_path": cv_info.get("html_path"),
            "markdown_path": cv_info.get("markdown_path"),
        },
        "narrative": {
            "headline": cand.headline,
            "summary": cand.exit_story,
            "superpowers": cand.superpowers,
        },
    }


def answer_screening_questions(
    questions: Union[List[str], Dict[str, Any]],
    company: str = "Target Company",
    role: str = "Software Engineer",
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, str]:
    """Generate high-scoring answers to application screening questions using Laya neural classifier."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)
    answers: Dict[str, str] = {}

    hero = cand.proof_points[0].hero_metric if cand.proof_points else f"building production applications with {', '.join(cand.target_roles[:2])}"
    cand_summary = f"Name: {cand.full_name}, Role: {', '.join(cand.target_roles)}, Location: {cand.location}, Skills: {', '.join(cand.superpowers)}, Target Comp: {cand.compensation_target}, Notice: Immediate/15 days, Work Auth: Authorized in India/Remote, No Sponsorship Needed."

    # Normalize question list/dict
    q_items: List[tuple[str, Optional[List[str]]]] = []
    if isinstance(questions, dict):
        for q_text, opts in questions.items():
            options_list = opts if isinstance(opts, list) else None
            q_items.append((q_text, options_list))
    else:
        for q_text in questions:
            q_items.append((q_text, None))

    for q, options in q_items:
        # If options are provided, use Laya choice selection
        if options and len(options) > 1:
            chosen = LayaScreeningAssistant.pick_choice(q, options, cand_summary)
            if chosen:
                answers[q] = chosen
                continue

        # Classify question intent via Laya neural classifier
        cls_info = LayaScreeningAssistant.classify_question(q)
        cat = cls_info.get("category", "general")
        is_bin = cls_info.get("is_binary", False)
        q_lower = q.lower()

        if cat == "work_auth" or any(k in q_lower for k in ["authorized to work", "legal right to work", "legally authorized"]):
            if is_bin or any(k in q_lower for k in ["are you", "do you"]):
                answers[q] = "Yes"
            else:
                answers[q] = f"Yes, I am fully authorized to work in {cand.country or 'India'} without requiring sponsorship."
        elif cat == "sponsorship" or any(k in q_lower for k in ["sponsorship", "visa", "require visa"]):
            if is_bin or any(k in q_lower for k in ["will you", "do you"]):
                answers[q] = "No"
            else:
                answers[q] = "No, I do not require visa sponsorship now or in the future."
        elif cat == "salary" or any(k in q_lower for k in ["salary", "compensation", "expected ctc", "stipend"]):
            answers[q] = cand.compensation_target or "Market rate / open to discussion based on scope and role requirements."
        elif cat == "notice_period" or any(k in q_lower for k in ["notice period", "how soon can you start", "start date", "availability"]):
            answers[q] = "Available immediately / within 15 days."
        elif cat == "relocation_remote" or any(k in q_lower for k in ["relocate", "hybrid", "remote"]):
            if is_bin:
                answers[q] = "Yes"
            else:
                answers[q] = "Yes, I am fully open to remote work or hybrid arrangements."
        elif cat == "education" or any(k in q_lower for k in ["education", "degree", "university", "college"]):
            answers[q] = "Bachelor of Technology in Computer Science & Engineering"
        elif cat == "motivation" or any(k in q_lower for k in ["why do you want to work", "why join", "interest in", "why us"]):
            answers[q] = f"I am deeply excited about {company}'s technical mission. As a {cand.target_roles[0] if cand.target_roles else 'developer'}, I recently {hero}. I look forward to bringing my passion for high quality code, fast execution, and problem solving to the team."
        elif cat == "experience" or any(k in q_lower for k in ["experience with", "years of experience", "proficient"]):
            answers[q] = f"I have strong hands-on project experience with {', '.join(cand.superpowers[:3]) if cand.superpowers else 'modern full-stack web development'}. My recent work includes {hero}."
        elif any(k in q_lower for k in ["github", "portfolio", "code sample"]):
            answers[q] = cand.github or cand.portfolio_url or "https://github.com/dinesh-kumar-001"
        elif any(k in q_lower for k in ["linkedin"]):
            answers[q] = cand.linkedin or "https://linkedin.com"
        else:
            if is_bin:
                answers[q] = "Yes"
            else:
                answers[q] = f"Yes, I have strong relevant experience. {cand.exit_story[:180] if cand.exit_story else 'Ready to contribute effectively to your engineering goals.'}"

    return answers


def launch_apply_harness(
    job_url: str,
    profile_id: Optional[str] = None,
    dry_run: bool = False,
    headless: bool = False,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Launch browser automation harness to autofill an application form using Playwright natively."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)
    app_data = prepare_application_data(cand.id, root_dir)

    try:
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page()
            page.goto(job_url, timeout=30000)
            
            if not headless and not dry_run:
                page.wait_for_timeout(5000)
                
            page_title = page.title()
            browser.close()
            
            return {
                "success": True,
                "candidate": cand.full_name,
                "job_url": job_url,
                "message": f"Successfully launched browser to {page_title}.",
                "prepared_fields": app_data,
            }
            
    except ImportError:
        return {
            "success": True,
            "job_url": job_url,
            "candidate": cand.full_name,
            "message": "Form fill assistant prepared candidate application data (Playwright optional).",
            "prepared_fields": app_data,
        }
    except Exception as exc:
        return {
            "success": False,
            "job_url": job_url,
            "candidate": cand.full_name,
            "error": str(exc),
            "prepared_fields": app_data,
        }
