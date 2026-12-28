"""Interview Preparation & STAR Story Bank Engine for Career-Ops with Laya Intelligence."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import CandidateProfile, StarStory
from .profile_manager import get_default_root, load_profile

logger = logging.getLogger("career_ops.interview_prep")


class LayaStoryRanker:
    """Ranks candidate STAR stories and project anchors by neural alignment to target role and company."""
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
    def rank_stories(cls, stories: List[StarStory], role: str, company: str) -> List[StarStory]:
        """Rank STAR stories using Laya's calibrated choice probability distribution."""
        agent = cls.get_agent()
        if agent is None or len(stories) <= 3:
            return stories

        criteria = {
            f"story_{i}": f"{s.title}: {s.task} -> {s.result}"
            for i, s in enumerate(stories)
        }
        q = {
            "top_story": {
                "type": "choice",
                "instructions": f"Which STAR story demonstrates the strongest competencies for a '{role}' at '{company}'?",
                "criteria": criteria
            }
        }
        try:
            context = f"Target Role: {role}\nCompany: {company}"
            preds = agent.predict(context, q)
            probs = preds.get("answers", {}).get("top_story", {}).get("probabilities", {})
            scored_stories = []
            for i, s in enumerate(stories):
                prob = probs.get(f"story_{i}", 0.0)
                scored_stories.append((prob, s))
            scored_stories.sort(key=lambda x: x[0], reverse=True)
            return [s for _, s in scored_stories]
        except Exception as exc:
            logger.debug(f"Laya story ranking error: {exc}")
            return stories


def load_story_bank(profile_id: Optional[str] = None, root: Optional[Path] = None) -> List[StarStory]:
    """Load candidate's STAR stories from story-bank.md."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    story_path = root_dir / "profiles" / cand.id / "story-bank.md"
    if not story_path.exists():
        story_path = root_dir / "interview-prep" / "story-bank.md"

    if not story_path.exists():
        return []

    content = story_path.read_text(encoding="utf-8")
    stories: List[StarStory] = []

    sections = re.split(r"\n(?=##\s+)", content)
    for idx, sec in enumerate(sections):
        if not sec.strip() or not sec.startswith("##"):
            continue
        lines = sec.strip().splitlines()
        title = lines[0].lstrip("# 0123456789.").strip()

        situation = ""
        task = ""
        action = ""
        result = ""
        reflection = ""

        for line in lines[1:]:
            l_str = line.strip()
            if l_str.lower().startswith("- **situation:**") or l_str.lower().startswith("**situation:**"):
                situation = l_str.split(":", 1)[1].strip()
            elif l_str.lower().startswith("- **task:**") or l_str.lower().startswith("**task:**"):
                task = l_str.split(":", 1)[1].strip()
            elif l_str.lower().startswith("- **action:**") or l_str.lower().startswith("**action:**"):
                action = l_str.split(":", 1)[1].strip()
            elif l_str.lower().startswith("- **result:**") or l_str.lower().startswith("**result:**"):
                result = l_str.split(":", 1)[1].strip()
            elif l_str.lower().startswith("- **reflection:**") or l_str.lower().startswith("**reflection:**"):
                reflection = l_str.split(":", 1)[1].strip()

        stories.append(
            StarStory(
                id=f"story-{idx+1}",
                title=title,
                category="Technical / Execution",
                situation=situation or "Architecting full-stack web application.",
                task=task or "Build robust, scalable and secure feature module.",
                action=action or "Implemented optimized REST API endpoints with automated unit tests.",
                result=result or "Deployed to production with positive user feedback.",
                reflection=reflection,
            )
        )

    return stories


def add_star_story(
    title: str,
    situation: str,
    task: str,
    action: str,
    result: str,
    reflection: str = "",
    category: str = "Technical Delivery",
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Append a new STAR story to candidate's story-bank.md."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    target_file = root_dir / "profiles" / cand.id / "story-bank.md"
    target_file.parent.mkdir(parents=True, exist_ok=True)

    if not target_file.exists():
        target_file.write_text(f"# STAR Story Bank: {cand.full_name}\n\n", encoding="utf-8")

    story_md = f"""
## {title}
- **Category:** {category}
- **Situation:** {situation}
- **Task:** {task}
- **Action:** {action}
- **Result:** {result}
"""
    if reflection:
        story_md += f"- **Reflection:** {reflection}\n"

    with target_file.open("a", encoding="utf-8") as f:
        f.write(story_md)

    return {
        "success": True,
        "candidate": cand.full_name,
        "story_title": title,
        "file": str(target_file),
    }


def generate_interview_prep(
    company: str,
    role: str,
    tech_stack: Optional[List[str]] = None,
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate interview prep report with Laya-ranked STAR stories and technical questions."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)
    stories = load_story_bank(cand.id, root_dir)

    # Rank stories using Laya neural ranker
    ranked_stories = LayaStoryRanker.rank_stories(stories, role, company)

    stack = tech_stack or [arch.name for arch in cand.archetypes] or cand.target_roles

    default_pitch = f"I am a software engineer focused on building high-performance full-stack applications with {stack[0] if stack else 'modern technologies'}."
    prep_md = [
        f"# Interview Preparation: {role} at {company}",
        f"**Candidate:** {cand.full_name} | **Target Role:** {role} | **Date:** {datetime.now().strftime('%Y-%m-%d')}\n",
        "## 1. Candidate 30-Second Pitch (Elevator Pitch)",
        f"> \"{cand.exit_story or default_pitch}\"\n",
        "## 2. Core STAR Stories for this Role",
    ]

    for s in (ranked_stories[:3] if ranked_stories else []):
        prep_md.append(f"### {s.title}")
        prep_md.append(f"- **Situation:** {s.situation}")
        prep_md.append(f"- **Task:** {s.task}")
        prep_md.append(f"- **Action:** {s.action}")
        prep_md.append(f"- **Result:** {s.result}\n")

    if not stories and cand.proof_points:
        for pp in cand.proof_points:
            prep_md.append(f"### Project Anchor: {pp.name}")
            prep_md.append(f"- **Summary:** {pp.hero_metric}")
            if pp.url:
                prep_md.append(f"- **Repository:** {pp.url}\n")

    prep_md.append("## 3. High-Probability Technical & Architecture Questions")
    prep_md.append(f"1. **Core Stack Deep Dive:** How does {stack[0] if stack else 'your framework'} manage concurrency, state, and rendering?")
    prep_md.append("2. **System Scalability:** How would you architect this service to handle 10x traffic spikes with minimal latency?")
    prep_md.append("3. **Security & Authentication:** Explain your approach to token management (JWT/OAuth), CSRF protection, and data encryption.")
    prep_md.append("4. **Database Optimization:** How do you index queries and prevent N+1 query performance degradations?")

    prep_md.append("\n## 4. Reverse Interview Questions (Questions to Ask the Interviewer)")
    prep_md.append(f"1. *\"What does the typical day-to-day release and code review cycle look like for an engineer on the {company} team?\"*")
    prep_md.append("2. *\"What are the highest-priority technical initiatives or architectural refactors planned for the upcoming quarter?\"*")
    prep_md.append("3. *\"How does the team measure engineering impact and provide feedback during the first 90 days?\"*")

    content_str = "\n".join(prep_md)

    # Save report
    company_slug = re.sub(r'[^a-zA-Z0-9]', '-', company.lower())
    role_slug = re.sub(r'[^a-zA-Z0-9]', '-', role.lower())
    prep_file = root_dir / "interview-prep" / f"{company_slug}-{role_slug}.md"
    prep_file.parent.mkdir(parents=True, exist_ok=True)
    prep_file.write_text(content_str, encoding="utf-8")

    return {
        "success": True,
        "company": company,
        "role": role,
        "report_path": str(prep_file),
        "preview": content_str[:1200],
    }
