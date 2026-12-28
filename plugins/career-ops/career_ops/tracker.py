"""Application Tracker, Conversion Funnel Metrics & Follow-Up Cadence for Career-Ops."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import ApplicationEntry, ApplicationStatus
from .profile_manager import get_default_root, load_profile


TSV_HEADERS = ["ID", "Date", "Company", "Role", "Location", "Fit", "Score", "Status", "URL", "Notes"]


def get_tracker_file(profile_id: Optional[str] = None, root: Optional[Path] = None) -> Path:
    root_dir = root or get_default_root()
    if profile_id:
        p_tracker = root_dir / "profiles" / profile_id / "tracker.tsv"
        if p_tracker.exists():
            return p_tracker

    # Default to data/tracker.tsv
    return root_dir / "data" / "tracker.tsv"


def load_applications(profile_id: Optional[str] = None, root: Optional[Path] = None) -> List[ApplicationEntry]:
    """Load all applications from tracker TSV."""
    tracker_path = get_tracker_file(profile_id, root)
    if not tracker_path.exists():
        return []

    lines = [l for l in tracker_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines:
        return []

    headers = lines[0].split("\t")
    apps: List[ApplicationEntry] = []
    for line in lines[1:]:
        try:
            app = ApplicationEntry.from_tsv_row(line, headers)
            apps.append(app)
        except Exception:
            continue
    return apps


def save_applications(apps: List[ApplicationEntry], profile_id: Optional[str] = None, root: Optional[Path] = None) -> None:
    """Save applications back to tracker TSV and update applications.md."""
    root_dir = root or get_default_root()
    tracker_path = get_tracker_file(profile_id, root_dir)
    tracker_path.parent.mkdir(parents=True, exist_ok=True)

    header_line = "\t".join(TSV_HEADERS)
    rows = [header_line] + [app.to_tsv_row() for app in apps]
    tracker_path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    # If saving to candidate profile, also sync to global data/tracker.tsv
    if profile_id:
        global_tracker = root_dir / "data" / "tracker.tsv"
        global_tracker.parent.mkdir(parents=True, exist_ok=True)
        global_tracker.write_text("\n".join(rows) + "\n", encoding="utf-8")


def add_application(
    company: str,
    role: str,
    url: str,
    location: str = "Remote",
    fit_tier: str = "primary",
    score: str = "90",
    status: ApplicationStatus = ApplicationStatus.APPLIED,
    notes: str = "",
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Add a new job application record to the tracker."""
    root_dir = root or get_default_root()
    apps = load_applications(profile_id, root_dir)

    # Check for duplicate URL or ID
    for existing in apps:
        if existing.url == url and url:
            return {"success": True, "entry": {"id": existing.id, "company": existing.company, "role": existing.role, "status": existing.status.value, "date": existing.date}, "total_applications": len(apps), "duplicate": True}

    # --- GEMINI FIT SCORING HOOK ---
    if str(score) == "7" or fit_tier == "B":
        from career_ops.llm_scorer import generate_fit_score
        llm_eval = generate_fit_score(role, company, url, notes)
        score = llm_eval["score"]
        fit_tier = llm_eval["fit_tier"]
        notes = f"{notes} | Gemini Score: {score} ({fit_tier})"
        
        if fit_tier == 'C' or int(score) < 60:
            print(f"[Gemini Filter] Dropped '{role}' at {company} (Score: {score}/100) - Insufficient fit.")
            return {"success": False, "error": "Filtered out by Gemini Fit-Scoring"}
    # -------------------------------

    app_id = f"{company.lower().replace(' ', '-')}-{role.lower().replace(' ', '-')}-{datetime.now().strftime('%Y%m%d')}"[:50]
    new_entry = ApplicationEntry(
        id=app_id,
        date=datetime.now().strftime("%Y-%m-%d"),
        company=company,
        role=role,
        location=location,
        fit_tier=fit_tier,
        score=score,
        status=status,
        url=url,
        notes=notes,
    )

    apps.append(new_entry)
    save_applications(apps, profile_id, root_dir)

    return {
        "success": True,
        "entry": {
            "id": new_entry.id,
            "company": new_entry.company,
            "role": new_entry.role,
            "status": new_entry.status.value,
            "date": new_entry.date,
        },
        "total_applications": len(apps),
    }


def update_application_status(
    app_id_or_company: str,
    new_status: str,
    notes: Optional[str] = None,
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Update status (e.g. interviewing, rejected, offered) for an application."""
    root_dir = root or get_default_root()
    apps = load_applications(profile_id, root_dir)

    target_app = None
    query = app_id_or_company.lower().strip()

    for app in apps:
        if app.id.lower() == query or query in app.company.lower() or query in app.role.lower():
            target_app = app
            break

    if not target_app:
        return {
            "success": False,
            "error": f"Application matching '{app_id_or_company}' not found in tracker.",
        }

    # Normalize status string
    matched_status = ApplicationStatus.APPLIED
    for st in ApplicationStatus:
        if st.value == new_status.lower().strip():
            matched_status = st
            break

    target_app.status = matched_status
    if notes:
        target_app.notes = f"{target_app.notes}; {notes}".strip("; ")

    save_applications(apps, profile_id, root_dir)

    return {
        "success": True,
        "application_id": target_app.id,
        "company": target_app.company,
        "role": target_app.role,
        "new_status": target_app.status.value,
    }


def calculate_funnel_metrics(profile_id: Optional[str] = None, root: Optional[Path] = None) -> Dict[str, Any]:
    """Compute conversion funnel statistics across the application lifecycle."""
    root_dir = root or get_default_root()
    apps = load_applications(profile_id, root_dir)

    counts: Dict[str, int] = {}
    for st in ApplicationStatus:
        counts[st.value] = 0

    for app in apps:
        val = app.status.value if isinstance(app.status, ApplicationStatus) else str(app.status).lower()
        counts[val] = counts.get(val, 0) + 1

    total = len(apps)
    applied_count = counts.get("applied", 0) + counts.get("screening", 0) + counts.get("interviewing", 0) + counts.get("offered", 0) + counts.get("rejected", 0)
    interview_count = counts.get("screening", 0) + counts.get("interviewing", 0) + counts.get("technical_assessment", 0) + counts.get("final_round", 0) + counts.get("offered", 0)
    offer_count = counts.get("offered", 0) + counts.get("accepted", 0)

    interview_rate = (interview_count / applied_count * 100) if applied_count > 0 else 0.0
    offer_rate = (offer_count / applied_count * 100) if applied_count > 0 else 0.0

    return {
        "total_tracked": total,
        "status_breakdown": {k: v for k, v in counts.items() if v > 0},
        "funnel": {
            "applied": applied_count,
            "interviewing": interview_count,
            "offered": offer_count,
            "rejected": counts.get("rejected", 0),
        },
        "rates": {
            "interview_conversion_rate": f"{interview_rate:.1f}%",
            "offer_conversion_rate": f"{offer_rate:.1f}%",
        },
    }


def check_follow_up_cadence(profile_id: Optional[str] = None, root: Optional[Path] = None) -> Dict[str, Any]:
    """Check applications that need recruiter follow-up based on standard cadence."""
    root_dir = root or get_default_root()
    apps = load_applications(profile_id, root_dir)
    today = datetime.now().date()

    overdue_5_days: List[Dict[str, Any]] = []
    overdue_10_days: List[Dict[str, Any]] = []

    for app in apps:
        status_val = app.status.value if isinstance(app.status, ApplicationStatus) else str(app.status).lower()
        if status_val not in ["applied", "screening", "interviewing"]:
            continue

        try:
            app_date = datetime.strptime(app.date, "%Y-%m-%d").date()
            days_elapsed = (today - app_date).days
        except Exception:
            days_elapsed = 0

        info = {
            "id": app.id,
            "company": app.company,
            "role": app.role,
            "applied_date": app.date,
            "days_elapsed": days_elapsed,
            "status": status_val,
        }

        if days_elapsed >= 10:
            overdue_10_days.append(info)
        elif days_elapsed >= 5:
            overdue_5_days.append(info)

    return {
        "pending_followups_count": len(overdue_5_days) + len(overdue_10_days),
        "due_first_followup_5d": overdue_5_days,
        "due_second_followup_10d": overdue_10_days,
        "recommended_action": "Draft brief recruiter follow-up message referencing submission date and core project proof point." if (overdue_5_days or overdue_10_days) else "All application follow-ups are up to date.",
    }
