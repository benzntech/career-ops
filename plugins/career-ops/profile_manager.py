"""Candidate Profile Manager for Career-Ops Python Plugin."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:
    yaml = None

from .models import CandidateArchetype, CandidateProfile, CandidateProofPoint


def get_default_root() -> Path:
    env_root = os.environ.get("CAREER_OPS_ROOT")
    if env_root and Path(env_root).is_dir():
        return Path(env_root)

    # If running from plugins/career-ops, root is 2 levels up
    current = Path(__file__).resolve().parent
    if (current.parent.parent / "package.json").exists() or (current.parent.parent / "config").exists():
        return current.parent.parent

    # Check common default locations
    default_loc = Path("/Volumes/External/bensonmac/Documents/BensonProject/career-ops")
    if default_loc.is_dir():
        return default_loc

    return Path.cwd()


def get_active_profile_id(root: Optional[Path] = None) -> str:
    root_dir = root or get_default_root()
    active_file = root_dir / ".active_profile"
    if active_file.exists():
        content = active_file.read_text(encoding="utf-8").strip()
        if content:
            return content
    return "benson-kb"


def parse_yaml_file(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    content = path.read_text(encoding="utf-8")
    if yaml is not None:
        try:
            return yaml.safe_load(content) or {}
        except Exception:
            pass
    
    # Simple key-value fallback parser if yaml module fails
    data: Dict[str, Any] = {}
    current_section = ""
    for line in content.splitlines():
        line_s = line.strip()
        if not line_s or line_s.startswith("#"):
            continue
        if ":" in line_s and not line.startswith(" ") and not line.startswith("\t"):
            key, _, val = line_s.partition(":")
            current_section = key.strip()
            data[current_section] = val.strip().strip('"').strip("'") or {}
    return data


def load_profile(profile_id: Optional[str] = None, root: Optional[Path] = None) -> CandidateProfile:
    root_dir = root or get_default_root()
    pid = profile_id or get_active_profile_id(root_dir)

    profile_dir = root_dir / "profiles" / pid
    yml_file = profile_dir / "profile.yml"
    if not yml_file.exists():
        # Fallback to root config/profile.yml
        yml_file = root_dir / "config" / "profile.yml"

    cv_file = profile_dir / "cv.md"
    if not cv_file.exists():
        cv_file = root_dir / "cv.md"

    raw_data = parse_yaml_file(yml_file) if yml_file.exists() else {}
    cv_md = cv_file.read_text(encoding="utf-8") if cv_file.exists() else ""

    candidate_dict = raw_data.get("candidate", {})
    target_roles_dict = raw_data.get("target_roles", {})
    narrative_dict = raw_data.get("narrative", {})
    comp_dict = raw_data.get("compensation", {})
    loc_dict = raw_data.get("location", {})

    archetypes: List[CandidateArchetype] = []
    for arch in target_roles_dict.get("archetypes", []):
        if isinstance(arch, dict):
            archetypes.append(
                CandidateArchetype(
                    name=arch.get("name", "Software Engineer"),
                    level=arch.get("level", "Entry/Junior"),
                    fit=arch.get("fit", "primary"),
                    keywords=arch.get("keywords", []),
                )
            )

    proof_points: List[CandidateProofPoint] = []
    for pp in narrative_dict.get("proof_points", []):
        if isinstance(pp, dict):
            proof_points.append(
                CandidateProofPoint(
                    name=pp.get("name", ""),
                    url=pp.get("url", ""),
                    hero_metric=pp.get("hero_metric", ""),
                    technologies=pp.get("technologies", []),
                )
            )

    return CandidateProfile(
        id=pid,
        full_name=candidate_dict.get("full_name") or pid.replace("-", " ").title(),
        email=candidate_dict.get("email", ""),
        phone=candidate_dict.get("phone", ""),
        location=candidate_dict.get("location") or loc_dict.get("city", "") or "Remote",
        country=loc_dict.get("country", "India"),
        city=loc_dict.get("city", ""),
        linkedin=candidate_dict.get("linkedin", ""),
        github=candidate_dict.get("github", ""),
        portfolio_url=candidate_dict.get("portfolio_url", ""),
        twitter=candidate_dict.get("twitter", ""),
        target_roles=target_roles_dict.get("primary", ["Software Engineer"]),
        archetypes=archetypes,
        headline=narrative_dict.get("headline", ""),
        exit_story=narrative_dict.get("exit_story", ""),
        superpowers=narrative_dict.get("superpowers", []),
        proof_points=proof_points,
        compensation_target=comp_dict.get("target_range", ""),
        compensation_minimum=comp_dict.get("minimum", ""),
        compensation_currency=comp_dict.get("currency", "INR"),
        location_flexibility=comp_dict.get("location_flexibility", "Remote"),
        cv_markdown=cv_md,
        raw_config=raw_data,
    )


def list_profiles(root: Optional[Path] = None) -> List[Dict[str, Any]]:
    root_dir = root or get_default_root()
    active_id = get_active_profile_id(root_dir)
    profiles_dir = root_dir / "profiles"

    result = []
    if profiles_dir.exists():
        for entry in sorted(profiles_dir.iterdir()):
            if entry.is_dir() and not entry.name.startswith("_") and not entry.name.startswith("."):
                pid = entry.name
                p_obj = load_profile(pid, root_dir)
                tracker_file = entry / "tracker.tsv"
                app_count = 0
                if tracker_file.exists():
                    lines = [l for l in tracker_file.read_text(encoding="utf-8").strip().splitlines() if l.strip()]
                    app_count = max(0, len(lines) - 1)

                result.append({
                    "id": pid,
                    "name": p_obj.full_name,
                    "email": p_obj.email,
                    "location": p_obj.location,
                    "primary_roles": p_obj.target_roles,
                    "applications_count": app_count,
                    "is_active": pid == active_id,
                })

    # If no profile directory exists, check root
    if not result:
        root_profile = load_profile(active_id, root_dir)
        result.append({
            "id": active_id,
            "name": root_profile.full_name,
            "email": root_profile.email,
            "location": root_profile.location,
            "primary_roles": root_profile.target_roles,
            "applications_count": 0,
            "is_active": True,
        })

    return result


def switch_profile(profile_id: str, root: Optional[Path] = None) -> Dict[str, Any]:
    root_dir = root or get_default_root()
    target_dir = root_dir / "profiles" / profile_id
    if not target_dir.exists() and not (root_dir / "config" / "profile.yml").exists():
        return {
            "success": False,
            "error": f"Profile '{profile_id}' does not exist at {target_dir}",
        }

    active_file = root_dir / ".active_profile"
    active_file.write_text(profile_id + "\n", encoding="utf-8")

    # Sync into root symlinks / files if active profile has dedicated files
    if target_dir.exists():
        src_profile_yml = target_dir / "profile.yml"
        dst_profile_yml = root_dir / "config" / "profile.yml"
        if src_profile_yml.exists():
            shutil.copy2(src_profile_yml, dst_profile_yml)

        src_cv = target_dir / "cv.md"
        dst_cv = root_dir / "cv.md"
        if src_cv.exists():
            shutil.copy2(src_cv, dst_cv)

        src_story = target_dir / "story-bank.md"
        dst_story = root_dir / "interview-prep" / "story-bank.md"
        if src_story.exists():
            dst_story.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_story, dst_story)

    return {
        "success": True,
        "active_profile": profile_id,
        "message": f"Successfully switched active profile to '{profile_id}'",
    }


def create_profile(
    profile_id: str,
    name: str,
    email: str,
    role: str = "Software Engineer",
    location: str = "Remote, India",
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    root_dir = root or get_default_root()
    target_dir = root_dir / "profiles" / profile_id
    if target_dir.exists():
        return {
            "success": False,
            "error": f"Profile '{profile_id}' already exists at {target_dir}",
        }

    template_dir = root_dir / "profiles" / "_template"
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "reports").mkdir(exist_ok=True)
    (target_dir / "output").mkdir(exist_ok=True)

    # Initial profile YAML content
    profile_yaml_content = f"""# Career-Ops Profile: {name}
candidate:
  full_name: "{name}"
  email: "{email}"
  phone: ""
  location: "{location}"
  linkedin: ""
  portfolio_url: ""
  github: ""
  twitter: ""

target_roles:
  primary:
    - "{role}"
  archetypes:
    - name: "{role}"
      level: "Entry/Junior"
      fit: "primary"

narrative:
  headline: "{name} | {role}"
  exit_story: "Passionate software engineer focused on building robust and scalable applications."
  superpowers:
    - "Full-stack development"
    - "Clean code and system architecture"
  proof_points: []

compensation:
  target_range: "Market Rate"
  currency: "INR"
  minimum: ""
  location_flexibility: "{location}"

location:
  country: "India"
  city: "{location.split(',')[0].strip()}"
  timezone: "IST (UTC+5:30)"
"""
    (target_dir / "profile.yml").write_text(profile_yaml_content, encoding="utf-8")

    # Initial CV Markdown
    cv_md_content = f"""# {name}
**{email}** | **{location}**

## Summary
Driven {role} with strong hands-on experience developing software solutions.

## Experience
### Software Engineer (Intern/Junior)
*Company Name* | *Dates*
- Developed core modules and maintained production features.
- Collaborated with engineering teams using Agile workflows.

## Education
### Bachelor of Engineering / Technology
*University Name* | *Graduation Year*

## Technical Skills
- **Languages:** Python, JavaScript, TypeScript, Java
- **Frameworks:** React, Node.js, Express, FastAPI
- **Databases:** PostgreSQL, MongoDB, Redis
- **Tools:** Git, Docker, Linux, CI/CD
"""
    (target_dir / "cv.md").write_text(cv_md_content, encoding="utf-8")

    # Initial tracker TSV
    (target_dir / "tracker.tsv").write_text("ID\tDate\tCompany\tRole\tLocation\tFit\tScore\tStatus\tURL\tNotes\n", encoding="utf-8")

    # Initial STAR story bank
    (target_dir / "story-bank.md").write_text(f"""# STAR Story Bank: {name}

## 1. Technical Delivery & Architecture
- **Situation:** Building core product capability.
- **Task:** Deliver reliable high-performance endpoint.
- **Action:** Implemented optimized algorithms with automated tests.
- **Result:** Decreased latency by 35% and zero critical bugs.
""", encoding="utf-8")

    return {
        "success": True,
        "profile_id": profile_id,
        "path": str(target_dir),
        "message": f"Created candidate profile '{profile_id}' for {name}",
    }


def delete_profile(profile_id: str, root: Optional[Path] = None) -> Dict[str, Any]:
    root_dir = root or get_default_root()
    target_dir = root_dir / "profiles" / profile_id
    if not target_dir.exists():
        return {"success": False, "error": f"Profile '{profile_id}' not found."}

    active_id = get_active_profile_id(root_dir)
    if active_id == profile_id:
        return {"success": False, "error": f"Cannot delete currently active profile '{profile_id}'. Switch to another profile first."}

    shutil.rmtree(target_dir)
    return {"success": True, "message": f"Deleted profile '{profile_id}'."}


def validate_profile(profile_id: str, root: Optional[Path] = None) -> Dict[str, Any]:
    root_dir = root or get_default_root()
    p = load_profile(profile_id, root_dir)
    issues = []
    warnings = []

    if not p.full_name:
        issues.append("Missing candidate full_name in profile.yml")
    if not p.email:
        warnings.append("Candidate email is empty")
    if not p.target_roles:
        issues.append("No primary target roles defined in target_roles.primary")
    if not p.cv_markdown.strip():
        issues.append("cv.md is missing or empty")
    if not p.superpowers:
        warnings.append("No superpowers listed in narrative")

    return {
        "profile_id": profile_id,
        "valid": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
        "candidate_name": p.full_name,
        "target_roles_count": len(p.target_roles),
        "cv_length_chars": len(p.cv_markdown),
    }
