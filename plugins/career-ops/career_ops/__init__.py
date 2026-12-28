"""Career-Ops Plugin for Hermes Agent (Multi-Person Python Edition).

Plugin architecture:
  - register(ctx: PluginContext) -> None is the Hermes entry point
  - Tools use ctx.register_tool(name, toolset, schema, handler, description)
  - Slash commands use ctx.register_command(name, handler, description, args_hint)
  - Hooks use ctx.register_hook(name, handler) — guarded by _hook_supported()
  - ctx.llm.complete() routes through the host's configured model (no API keys needed)

Compatible with: Hermes gateway, Hermes CLI, Hermes desktop, cron headless.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable, Dict, Optional, Protocol

logger = logging.getLogger("hermes.plugins.career_ops")

__version__ = "1.0.0"


# ==========================================
# Hermes Plugin Context Protocol
# ==========================================

class PluginContext(Protocol):
    """Minimal Hermes plugin context surface used by this integration."""

    def register_command(self, name: str, handler: Callable[..., Any], **kwargs: Any) -> None: ...
    def register_hook(self, name: str, handler: Callable[..., Any]) -> None: ...
    def register_tool(self, name: str, toolset: str, schema: dict, handler: Callable, description: str, **kwargs: Any) -> None: ...


# ==========================================
# Lazy imports — keep register() fast
# ==========================================

def _import_profile_manager():
    from career_ops.profile_manager import (
        create_profile, delete_profile, get_active_profile_id,
        list_profiles, load_profile, switch_profile, validate_profile,
    )
    return {
        "create_profile": create_profile,
        "delete_profile": delete_profile,
        "get_active_profile_id": get_active_profile_id,
        "list_profiles": list_profiles,
        "load_profile": load_profile,
        "switch_profile": switch_profile,
        "validate_profile": validate_profile,
    }


def _import_evaluator():
    from career_ops.evaluator import evaluate_job
    return evaluate_job


def _import_cv_generator():
    from career_ops.cv_generator import generate_cv
    return generate_cv


def _import_scanner():
    from career_ops.job_scanner import run_scanner
    return run_scanner



def _import_liveness():
    from career_ops.liveness import check_job_liveness
    return check_job_liveness

def _import_portal_auth():
    from career_ops.portal_auth import portal_login, portal_status
    return {"portal_login": portal_login, "portal_status": portal_status}

def _import_tracker():
    from career_ops.tracker import (
        add_application, calculate_funnel_metrics,
        check_follow_up_cadence, load_applications,
        update_application_status,
    )
    return {
        "add_application": add_application,
        "calculate_funnel_metrics": calculate_funnel_metrics,
        "check_follow_up_cadence": check_follow_up_cadence,
        "load_applications": load_applications,
        "update_application_status": update_application_status,
    }


def _import_interview_prep():
    from career_ops.interview_prep import generate_interview_prep
    return generate_interview_prep


def _import_outreach():
    from career_ops.outreach import draft_outreach
    return draft_outreach


def _import_apply_harness():
    from career_ops.apply_harness import (
        answer_screening_questions, prepare_application_data,
    )
    return {
        "answer_screening_questions": answer_screening_questions,
        "prepare_application_data": prepare_application_data,
    }


# ==========================================
# Hook support guard (per SKILL.md best practice)
# ==========================================

def _hook_supported(name: str) -> bool:
    """True if the running Hermes core knows this hook name."""
    try:
        from hermes_cli.plugins import VALID_HOOKS
        return name in VALID_HOOKS
    except Exception:
        return True  # optimistic fallback — previous behaviour


# ==========================================
# Session key resolution (per SKILL.md: contextvar, NOT os.environ)
# ==========================================

_FALLBACK_SESSION_KEY = "agent:main:cli:direct:local"


def _live_session_key() -> str:
    """Resolve session key live from gateway contextvar, env fallback for CLI/cron."""
    try:
        from gateway.session_context import get_session_env
        key = get_session_env("HERMES_SESSION_KEY")
        if key:
            return key
    except Exception:
        pass
    return os.environ.get("HERMES_SESSION_KEY", _FALLBACK_SESSION_KEY)


# ==========================================
# Tool Handlers (sync, args: dict → dict)
# ==========================================

def _tool_status(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    trk = _import_tracker()
    active_id = pm["get_active_profile_id"]()
    profile = pm["load_profile"](active_id)
    apps = trk["load_applications"](active_id)
    return {
        "version": __version__,
        "active_profile": active_id,
        "candidate_name": profile.full_name,
        "target_roles": profile.target_roles,
        "location": profile.location,
        "tracked_applications": len(apps),
        "session_key": _live_session_key(),
        "status": "online",
    }


def _tool_list_profiles(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    profiles = pm["list_profiles"]()
    active_id = pm["get_active_profile_id"]()
    return {"active_profile": active_id, "count": len(profiles), "profiles": profiles}


def _tool_get_profile(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    pid = args.get("profile_id")
    profile = pm["load_profile"](pid)
    return {
        "profile_id": profile.id,
        "candidate": profile.to_dict(),
        "cv_excerpt": profile.cv_markdown[:1000] if profile.cv_markdown else "",
    }


def _tool_switch_profile(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    profile_id = args.get("profile_id", "").strip()
    if not profile_id:
        return {"success": False, "error": "Missing required parameter 'profile_id'"}
    return pm["switch_profile"](profile_id)


def _tool_create_profile(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    profile_id = args.get("profile_id", "").strip()
    name = args.get("name", "").strip()
    email = args.get("email", "").strip()
    role = args.get("role", "Software Engineer").strip()
    location = args.get("location", "Remote, India").strip()
    if not profile_id or not name or not email:
        return {"success": False, "error": "Parameters 'profile_id', 'name', and 'email' are required."}
    return pm["create_profile"](profile_id, name, email, role, location)


def _tool_delete_profile(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    profile_id = args.get("profile_id", "").strip()
    if not profile_id:
        return {"success": False, "error": "Missing required parameter 'profile_id'"}
    return pm["delete_profile"](profile_id)


def _tool_validate_profile(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    pm = _import_profile_manager()
    profile_id = args.get("profile_id") or pm["get_active_profile_id"]()
    return pm["validate_profile"](profile_id)


def _tool_evaluate_job(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    evaluate_job = _import_evaluator()
    job_desc = args.get("job_description", "").strip()
    profile_id = args.get("profile_id")
    if not job_desc:
        return {"success": False, "error": "Missing required parameter 'job_description'"}
    report = evaluate_job(job_desc, profile_id=profile_id)
    return {
        "success": True, "candidate": report.candidate_name,
        "job_title": report.job.title, "company": report.job.company,
        "fit_score": report.fit_score, "verdict": report.verdict,
        "tier": report.block_b.tier, "key_strengths": report.block_b.key_strengths,
        "potential_gaps": report.block_b.potential_gaps,
        "action_items": report.block_g.action_items,
        "markdown_report": report.to_markdown(),
    }


def _tool_generate_cv(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    generate_cv = _import_cv_generator()
    return generate_cv(
        profile_id=args.get("profile_id"),
        target_role=args.get("target_role"),
        company=args.get("company"),
    )


def _tool_scan_jobs(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    run_scanner = _import_scanner()
    sites = args.get("sites")
    sites_list = [s.strip() for s in sites.split(",")] if isinstance(sites, str) else sites
    return run_scanner(
        search_query=args.get("search_query"),
        location=args.get("location"),
        profile_id=args.get("profile_id"),
        results_wanted=args.get("results_wanted", 10),
        sites=sites_list,
    )


def _tool_get_tracker(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    trk = _import_tracker()
    profile_id = args.get("profile_id")
    apps = trk["load_applications"](profile_id)
    funnel = trk["calculate_funnel_metrics"](profile_id)
    return {
        "applications": [a.to_tsv_row() for a in apps],
        "count": len(apps),
        "funnel_metrics": funnel,
    }


def _tool_add_application(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    trk = _import_tracker()
    from career_ops.models import ApplicationStatus
    company = args.get("company", "").strip()
    role = args.get("role", "").strip()
    if not company or not role:
        return {"success": False, "error": "Parameters 'company' and 'role' are required."}
    status_str = args.get("status", "applied")
    matched_status = ApplicationStatus.APPLIED
    for st in ApplicationStatus:
        if st.value == status_str.lower().strip():
            matched_status = st
            break
    return trk["add_application"](
        company=company, role=role, url=args.get("url", ""),
        location=args.get("location", "Remote"),
        score=str(args.get("score", "90")), status=matched_status,
        notes=args.get("notes", ""), profile_id=args.get("profile_id"),
    )


def _tool_update_status(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    trk = _import_tracker()
    app_id = args.get("application_id_or_company", "").strip()
    new_status = args.get("status", "").strip()
    if not app_id or not new_status:
        return {"success": False, "error": "Parameters 'application_id_or_company' and 'status' are required."}
    return trk["update_application_status"](app_id, new_status, notes=args.get("notes"), profile_id=args.get("profile_id"))


def _tool_check_followups(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    trk = _import_tracker()
    return trk["check_follow_up_cadence"](args.get("profile_id"))


def _tool_prep_interview(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    generate_interview_prep = _import_interview_prep()
    company = args.get("company", "").strip()
    role = args.get("role", "").strip()
    if not company or not role:
        return {"success": False, "error": "Parameters 'company' and 'role' are required."}
    return generate_interview_prep(company, role, profile_id=args.get("profile_id"))


def _tool_draft_outreach(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    draft_outreach = _import_outreach()
    company = args.get("company", "").strip()
    role = args.get("role", "").strip()
    if not company or not role:
        return {"success": False, "error": "Parameters 'company' and 'role' are required."}
    return draft_outreach(
        company=company, role=role,
        recipient_name=args.get("recipient_name"),
        channel=args.get("channel", "linkedin_note"),
        profile_id=args.get("profile_id"),
    )


def _tool_fill_application(args: Dict[str, Any], ctx: Optional[Any] = None, **kwargs: Any) -> Dict[str, Any]:
    harness = _import_apply_harness()
    job_url = args.get("job_url", "").strip()
    questions = args.get("questions", [])
    profile_id = args.get("profile_id")
    if not job_url:
        return {"success": False, "error": "Parameter 'job_url' is required."}
    app_data = harness["prepare_application_data"](profile_id)
    answers = {}
    if questions:
        answers = harness["answer_screening_questions"](questions, profile_id=profile_id)
    return {"success": True, "job_url": job_url, "candidate_info": app_data, "screening_answers": answers}


# ==========================================
# Slash Command Handlers (async str → str per Hermes convention)
# ==========================================

async def _cmd_career_ops(args: str = "", **_kwargs: Any) -> str:
    """Show career-ops status and active candidate profile."""
    result = _tool_status({})
    return (
        f"🎯 **Career-Ops Command Center** (v{result['version']})\n"
        f"**Active Candidate:** {result['candidate_name']} (`{result['active_profile']}`)\n"
        f"**Target Roles:** {', '.join(result['target_roles'])}\n"
        f"**Location:** {result['location']}\n"
        f"**Tracked Applications:** {result['tracked_applications']}\n"
        f"**Status:** {result['status']}"
    )



async def _cmd_career_ops_dashboard(args: str = "", **kwargs) -> str:
    import subprocess
    from career_ops.profile_manager import get_default_root
    root = get_default_root()
    try:
        subprocess.Popen(
            ["tmux", "new-window", "-n", "CareerOps", f"cd {root}/dashboard && go run main.go"],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return "🚀 **Career-Ops Dashboard** launched in a new tmux window!"
    except Exception:
        return f"💡 To run the dashboard, open a new terminal and run:\n```bash\ncd {root}/dashboard && go run main.go\n```"

async def _cmd_career_ops_eval(args: str = "", **_kwargs: Any) -> str:
    """Evaluate a job description (7-Block A-G)."""
    if not args.strip():
        return "Usage: `/career-ops-eval <JD text or URL>`"
    result = _tool_evaluate_job({"job_description": args.strip()})
    if not result.get("success"):
        return f"❌ {result.get('error')}"
    return result.get("markdown_report", f"Score: {result['fit_score']}/100 | Verdict: {result['verdict']}")


async def _cmd_career_ops_profile(args: str = "", **_kwargs: Any) -> str:
    """List candidate profiles."""
    result = _tool_list_profiles({})
    lines = [f"👥 **{result['count']} Candidate Profile(s):**\n"]
    for p in result.get("profiles", []):
        active = "🌟" if p.get("is_active") else "  "
        lines.append(f"{active} `{p['id']}` — **{p['name']}** | Apps: {p['applications_count']}")
    return "\n".join(lines)


async def _cmd_career_ops_scan(args: str = "", **_kwargs: Any) -> str:
    """Scan job portals."""
    result = _tool_scan_jobs({"search_query": args.strip()} if args.strip() else {})
    lines = [f"🔍 Discovered **{result['new_unique_jobs']}** new jobs for {result['candidate']} ({result['location']}):"]
    for j in result.get("jobs", [])[:10]:
        lines.append(f"- [{j.get('source_site')}] **{j.get('title')}** @ {j.get('company')} — {j.get('url')}")
    return "\n".join(lines) if result["new_unique_jobs"] > 0 else f"No new jobs found for {result['candidate']}."


async def _cmd_career_ops_cv(args: str = "", **_kwargs: Any) -> str:
    """Generate tailored ATS resume."""
    result = _tool_generate_cv({"target_role": args.strip()} if args.strip() else {})
    return f"📄 ATS CV generated for **{result['candidate']}**:\n- HTML: `{result['html_path']}`\n- Markdown: `{result['markdown_path']}`"


async def _cmd_career_ops_tracker(args: str = "", **_kwargs: Any) -> str:
    """Show application pipeline and funnel."""
    result = _tool_get_tracker({})
    funnel = result.get("funnel_metrics", {})
    rates = funnel.get("rates", {})
    return (
        f"📊 **Application Pipeline** ({result['count']} tracked)\n"
        f"**Funnel:** {json.dumps(funnel.get('funnel', {}))}\n"
        f"**Interview Rate:** {rates.get('interview_conversion_rate', 'N/A')}\n"
        f"**Offer Rate:** {rates.get('offer_conversion_rate', 'N/A')}"
    )


async def _cmd_career_ops_prep(args: str = "", **_kwargs: Any) -> str:
    """Generate interview prep intel."""
    if not args.strip():
        return "Usage: `/career-ops-prep <company> [role]`"
    parts = args.strip().split(None, 1)
    company = parts[0]
    role = parts[1] if len(parts) > 1 else "Software Engineer"
    result = _tool_prep_interview({"company": company, "role": role})
    if result.get("success"):
        return f"💡 Interview Intel generated at `{result['report_path']}`\n\n{result.get('preview', '')}"
    return f"❌ {result.get('error')}"


async def _cmd_career_ops_outreach(args: str = "", **_kwargs: Any) -> str:
    """Draft recruiter outreach."""
    if not args.strip():
        return "Usage: `/career-ops-outreach <company> [role]`"
    parts = args.strip().split(None, 1)
    company = parts[0]
    role = parts[1] if len(parts) > 1 else "Software Engineer"
    result = _tool_draft_outreach({"company": company, "role": role})
    return result.get("message") or result.get("body") or json.dumps(result, indent=2)


# ==========================================
# Pre-LLM-Call Hook (context injection)
# ==========================================

def _make_pre_llm_call_handler():
    """Create a pre_llm_call handler that injects active candidate context."""
    def _on_pre_llm_call(**kwargs: Any) -> dict | str | None:
        """Inject active candidate profile context into every LLM turn."""
        try:
            pm = _import_profile_manager()
            active_id = pm["get_active_profile_id"]()
            profile = pm["load_profile"](active_id)
            context = (
                f"[Career-Ops Active Candidate: {profile.full_name} ({active_id}) | "
                f"Roles: {', '.join(profile.target_roles[:3])} | "
                f"Location: {profile.location}]"
            )
            return {"context": context}
        except Exception:
            return None
    return _on_pre_llm_call


# ==========================================
# Plugin Registration (Hermes entry point)
# ==========================================

def register(ctx: PluginContext) -> None:
    """Hermes plugin entry point — register tools, commands, and hooks."""
    logger.info("Registering Career-Ops Python Plugin (Multi-Person Edition)...")

    # ── Slash Commands (async handler → str) ────────────────────────
    if hasattr(ctx, "register_command"):
        ctx.register_command(
            "career-ops",
            handler=_cmd_career_ops,
            description="Career-Ops command center status and active candidate",
            args_hint="",
        )
        ctx.register_command(
            "career-ops-eval",
            handler=_cmd_career_ops_eval,
            description="7-Block (A-G) evaluation of a job description or URL",
            args_hint="<JD text or URL>",
        )
        ctx.register_command(
            "career-ops-profile",
            handler=_cmd_career_ops_profile,
            description="List and manage candidate profiles",
            args_hint="",
        )
        ctx.register_command(
            "career-ops-scan",
            handler=_cmd_career_ops_scan,
            description="Scrape live jobs across LinkedIn, Indeed, Glassdoor via JobSpy",
            args_hint="[keywords]",
        )
        ctx.register_command(
            "career-ops-cv",
            handler=_cmd_career_ops_cv,
            description="Generate tailored ATS resume in HTML/Markdown/PDF",
            args_hint="[target role]",
        )
        ctx.register_command(
            "career-ops-tracker",
            handler=_cmd_career_ops_tracker,
            description="Application pipeline funnel and conversion stats",
            args_hint="",
        )
        
        ctx.register_command(
            "career-ops-dashboard",
            handler=_cmd_career_ops_dashboard,
            description="Launch the Go terminal UI dashboard in a new tmux window",
            args_hint="",
        )

        ctx.register_command(
            "career-ops-prep",
            handler=_cmd_career_ops_prep,
            description="Generate interview prep intel and STAR story bank",
            args_hint="<company> [role]",
        )
        ctx.register_command(
            "career-ops-outreach",
            handler=_cmd_career_ops_outreach,
            description="Draft recruiter cold email or LinkedIn message",
            args_hint="<company> [role]",
        )

    # ── Native Tools (sync handler, args dict → dict) ───────────────
    if hasattr(ctx, "register_tool"):
        ctx.register_tool(
            name="career_ops_list_profiles",
            toolset="career_ops",
            schema={"type": "object", "properties": {}},
            handler=_tool_list_profiles,
            description="List all candidate profiles with active indicators and stats.",
        )
        ctx.register_tool(
            name="career_ops_get_profile",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string", "description": "Optional candidate profile ID (defaults to active)"}}},
            handler=_tool_get_profile,
            description="Get full candidate profile details, target roles, superpowers, and CV excerpt.",
        )
        ctx.register_tool(
            name="career_ops_switch_profile",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string", "description": "Candidate profile ID"}}, "required": ["profile_id"]},
            handler=_tool_switch_profile,
            description="Switch the active candidate profile.",
        )
        ctx.register_tool(
            name="career_ops_create_profile",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}, "name": {"type": "string"}, "email": {"type": "string"}, "role": {"type": "string"}, "location": {"type": "string"}}, "required": ["profile_id", "name", "email"]},
            handler=_tool_create_profile,
            description="Create and scaffold a new candidate profile from template.",
        )
        ctx.register_tool(
            name="career_ops_delete_profile",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}}, "required": ["profile_id"]},
            handler=_tool_delete_profile,
            description="Delete an inactive candidate profile directory.",
        )
        ctx.register_tool(
            name="career_ops_validate_profile",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}}},
            handler=_tool_validate_profile,
            description="Validate candidate profile completeness and data integrity.",
        )
        ctx.register_tool(
            name="career_ops_evaluate_job",
            toolset="career_ops",
            schema={"type": "object", "properties": {"job_description": {"type": "string", "description": "JD text or URL"}, "profile_id": {"type": "string"}}, "required": ["job_description"]},
            handler=_tool_evaluate_job,
            description="Full 7-Block Evaluation (A-G): match matrix, fit score 0-100, comp check, red flags, STAR anchors, verdict.",
        )
        ctx.register_tool(
            name="career_ops_generate_cv",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}, "target_role": {"type": "string"}, "company": {"type": "string"}}},
            handler=_tool_generate_cv,
            description="Generate tailored ATS-optimized CV in Markdown, HTML, and PDF.",
        )
        ctx.register_tool(
            name="career_ops_scan_jobs",
            toolset="career_ops",
            schema={"type": "object", "properties": {"search_query": {"type": "string"}, "location": {"type": "string"}, "profile_id": {"type": "string"}, "results_wanted": {"type": "integer"}, "sites": {"type": "string"}}},
            handler=_tool_scan_jobs,
            description="Scrape live jobs across LinkedIn, Indeed, Glassdoor, ZipRecruiter, Google Jobs.",
        )
        ctx.register_tool(
            name="career_ops_get_tracker",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}}},
            handler=_tool_get_tracker,
            description="Fetch application tracker and pipeline conversion funnel metrics.",
        )
        ctx.register_tool(
            name="career_ops_add_application",
            toolset="career_ops",
            schema={"type": "object", "properties": {"company": {"type": "string"}, "role": {"type": "string"}, "url": {"type": "string"}, "location": {"type": "string"}, "score": {"type": "string"}, "status": {"type": "string"}, "notes": {"type": "string"}, "profile_id": {"type": "string"}}, "required": ["company", "role"]},
            handler=_tool_add_application,
            description="Record a new job application in the tracker.",
        )
        ctx.register_tool(
            name="career_ops_update_application_status",
            toolset="career_ops",
            schema={"type": "object", "properties": {"application_id_or_company": {"type": "string"}, "status": {"type": "string"}, "notes": {"type": "string"}, "profile_id": {"type": "string"}}, "required": ["application_id_or_company", "status"]},
            handler=_tool_update_status,
            description="Update status of a tracked application (applied → screening → interviewing → offered/rejected).",
        )
        ctx.register_tool(
            name="career_ops_check_followups",
            toolset="career_ops",
            schema={"type": "object", "properties": {"profile_id": {"type": "string"}}},
            handler=_tool_check_followups,
            description="Check applications overdue for follow-up (>5 days, >10 days).",
        )
        ctx.register_tool(
            name="career_ops_prep_interview",
            toolset="career_ops",
            schema={"type": "object", "properties": {"company": {"type": "string"}, "role": {"type": "string"}, "profile_id": {"type": "string"}}, "required": ["company", "role"]},
            handler=_tool_prep_interview,
            description="Generate interview prep intel, STAR story anchors, and technical questions.",
        )
        ctx.register_tool(
            name="career_ops_draft_outreach",
            toolset="career_ops",
            schema={"type": "object", "properties": {"company": {"type": "string"}, "role": {"type": "string"}, "recipient_name": {"type": "string"}, "channel": {"type": "string"}, "profile_id": {"type": "string"}}, "required": ["company", "role"]},
            handler=_tool_draft_outreach,
            description="Draft recruiter or hiring manager outreach (linkedin_note, cold_email, follow_up).",
        )
        ctx.register_tool(
            name="career_ops_fill_application",
            toolset="career_ops",
            schema={"type": "object", "properties": {"job_url": {"type": "string"}, "questions": {"type": "array", "items": {"type": "string"}}, "profile_id": {"type": "string"}}, "required": ["job_url"]},
            handler=_tool_fill_application,
            description="Prepare form-fill data and screening question answers for job applications.",
        )
        ctx.register_tool(
            name="career_ops_status",
            toolset="career_ops",
            schema={"type": "object", "properties": {}},
            handler=_tool_status,
            description="Career-Ops health check, active profile, and application count.",
        )

    # ── Hook: pre_llm_call context injection (guarded) ──────────────
    if hasattr(ctx, "register_hook") and _hook_supported("pre_llm_call"):
        ctx.register_hook("pre_llm_call", _make_pre_llm_call_handler())
        logger.info("Career-Ops: registered pre_llm_call context injection hook.")
    else:
        logger.info("Career-Ops: pre_llm_call hook unavailable — context injection disabled.")

    # Expose for tests
    register._state = {  # type: ignore[attr-defined]
        "version": __version__,
    }

    logger.info("Career-Ops plugin registered: 16 tools, 8 slash commands.")
