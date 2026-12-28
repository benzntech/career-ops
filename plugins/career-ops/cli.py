"""Standalone CLI for Career-Ops Python Plugin."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Support running directly as a script or as a module/package
try:
    from .apply_harness import answer_screening_questions, launch_apply_harness, prepare_application_data
    from .cv_generator import generate_cv
    from .evaluator import evaluate_job
    from .interview_prep import generate_interview_prep, load_story_bank
    from .job_scanner import run_scanner
    from .outreach import draft_outreach
    from .profile_manager import (
        create_profile,
        delete_profile,
        get_active_profile_id,
        list_profiles,
        load_profile,
        switch_profile,
        validate_profile,
    )
    from .tracker import (
        add_application,
        calculate_funnel_metrics,
        check_follow_up_cadence,
        load_applications,
        update_application_status,
    )
except ImportError:
    # Running directly as python3 cli.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from career_ops.apply_harness import answer_screening_questions, launch_apply_harness, prepare_application_data
    from career_ops.cv_generator import generate_cv
    from career_ops.evaluator import evaluate_job
    from career_ops.interview_prep import generate_interview_prep, load_story_bank
    from career_ops.job_scanner import run_scanner
    from career_ops.outreach import draft_outreach
    from career_ops.profile_manager import (
        create_profile,
        delete_profile,
        get_active_profile_id,
        list_profiles,
        load_profile,
        switch_profile,
        validate_profile,
    )
    from career_ops.tracker import (
        add_application,
        calculate_funnel_metrics,
        check_follow_up_cadence,
        load_applications,
        update_application_status,
    )



def main() -> None:
    parser = argparse.ArgumentParser(description="Career-Ops Python Command Center (Hermes Edition)")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Status
    subparsers.add_parser("status", help="Show system status and active candidate profile")

    # Profile
    p_parser = subparsers.add_parser("profile", help="Manage candidate profiles")
    p_sub = p_parser.add_subparsers(dest="profile_action", help="Profile action")
    p_sub.add_parser("list", help="List all candidate profiles")
    p_sub.add_parser("active", help="Show active candidate profile")
    
    p_switch = p_sub.add_parser("switch", help="Switch active candidate")
    p_switch.add_argument("profile_id", help="Profile ID to switch to")

    p_create = p_sub.add_parser("create", help="Create new candidate profile")
    p_create.add_argument("profile_id", help="Profile ID")
    p_create.add_argument("--name", required=True, help="Full name")
    p_create.add_argument("--email", required=True, help="Email")
    p_create.add_argument("--role", default="Software Engineer", help="Primary target role")
    p_create.add_argument("--location", default="Remote, India", help="Location")

    p_del = p_sub.add_parser("delete", help="Delete a profile")
    p_del.add_argument("profile_id", help="Profile ID to delete")

    p_val = p_sub.add_parser("validate", help="Validate candidate profile")
    p_val.add_argument("profile_id", nargs="?", help="Profile ID")

    # Eval
    eval_parser = subparsers.add_parser("eval", help="Evaluate job description (7-Block A-G)")
    eval_parser.add_argument("job", help="Job description text, file, or URL")
    eval_parser.add_argument("--profile", help="Candidate profile ID")
    eval_parser.add_argument("--json", action="store_true", help="Output JSON")

    # Scan
    scan_parser = subparsers.add_parser("scan", help="Scan job portals (JobSpy & APIs)")
    scan_parser.add_argument("--search", help="Search keywords")
    scan_parser.add_argument("--location", help="Location")
    scan_parser.add_argument("--profile", help="Candidate profile ID")
    scan_parser.add_argument("--results", type=int, default=10, help="Results wanted")
    scan_parser.add_argument("--sites", help="Comma-separated sites: linkedin,indeed,glassdoor")

    # CV
    cv_parser = subparsers.add_parser("cv", help="Generate ATS CV")
    cv_parser.add_argument("--profile", help="Candidate profile ID")
    cv_parser.add_argument("--role", help="Target role title")
    cv_parser.add_argument("--company", help="Target company")

    # Tracker
    trk_parser = subparsers.add_parser("tracker", help="Application tracker & funnel")
    trk_sub = trk_parser.add_subparsers(dest="tracker_action", help="Tracker action")
    trk_sub.add_parser("list", help="List applications")
    trk_sub.add_parser("funnel", help="Show conversion funnel")
    trk_sub.add_parser("followup", help="Check follow-up cadence")

    trk_add = trk_sub.add_parser("add", help="Add application")
    trk_add.add_argument("--company", required=True, help="Company name")
    trk_add.add_argument("--role", required=True, help="Role")
    trk_add.add_argument("--url", default="", help="Job URL")
    trk_add.add_argument("--notes", default="", help="Notes")

    trk_upd = trk_sub.add_parser("update", help="Update application status")
    trk_upd.add_argument("app_id", help="Application ID or company")
    trk_upd.add_argument("status", help="New status (applied, interviewing, rejected, offered)")

    # Prep
    prep_parser = subparsers.add_parser("prep", help="Generate interview prep")
    prep_parser.add_argument("company", help="Company name")
    prep_parser.add_argument("role", help="Role title")
    prep_parser.add_argument("--profile", help="Candidate profile ID")

    # Outreach
    out_parser = subparsers.add_parser("outreach", help="Draft recruiter outreach")
    out_parser.add_argument("company", help="Company name")
    out_parser.add_argument("role", help="Role title")
    out_parser.add_argument("--name", help="Recipient name")
    out_parser.add_argument("--channel", default="linkedin_note", choices=["linkedin_note", "linkedin_inmail", "cold_email", "follow_up"])
    out_parser.add_argument("--profile", help="Candidate profile ID")

    # Apply
    apply_parser = subparsers.add_parser("apply", help="Launch apply harness")
    apply_parser.add_argument("url", help="Job application URL")
    apply_parser.add_argument("--profile", help="Candidate profile ID")
    apply_parser.add_argument("--dry-run", action="store_true", help="Dry run without waiting")

    args = parser.parse_args()

    if not args.command or args.command == "status":
        active_id = get_active_profile_id()
        p = load_profile(active_id)
        apps = load_applications(active_id)
        print("========================================================================")
        print("🎯 Career-Ops Python Command Center (Hermes Edition)")
        print("========================================================================")
        print(f"Active Candidate: {p.full_name} (`{p.id}`)")
        print(f"Email: {p.email} | Location: {p.location}")
        print(f"Target Roles: {', '.join(p.target_roles)}")
        print(f"Superpowers: {', '.join(p.superpowers[:3])}")
        print(f"Tracked Applications: {len(apps)}")
        print("========================================================================")
        return

    if args.command == "profile":
        if args.profile_action == "list" or not args.profile_action:
            profiles = list_profiles()
            print(f"\nFound {len(profiles)} Candidate Profile(s):")
            for p in profiles:
                active_mark = "🌟 [ACTIVE]" if p.get("is_active") else "  "
                print(f"{active_mark} {p['id']:<20} | {p['name']:<22} | Apps: {p['applications_count']}")
        elif args.profile_action == "active":
            print(get_active_profile_id())
        elif args.profile_action == "switch":
            res = switch_profile(args.profile_id)
            print(json.dumps(res, indent=2))
        elif args.profile_action == "create":
            res = create_profile(args.profile_id, args.name, args.email, args.role, args.location)
            print(json.dumps(res, indent=2))
        elif args.profile_action == "delete":
            res = delete_profile(args.profile_id)
            print(json.dumps(res, indent=2))
        elif args.profile_action == "validate":
            res = validate_profile(args.profile_id or get_active_profile_id())
            print(json.dumps(res, indent=2))

    elif args.command == "eval":
        job_text = args.job
        if Path(job_text).exists():
            job_text = Path(job_text).read_text(encoding="utf-8")
        report = evaluate_job(job_text, profile_id=args.profile)
        if args.json:
            print(json.dumps({
                "candidate": report.candidate_name,
                "fit_score": report.fit_score,
                "verdict": report.verdict,
                "tier": report.block_b.tier,
                "strengths": report.block_b.key_strengths,
                "gaps": report.block_b.potential_gaps,
            }, indent=2))
        else:
            print(report.to_markdown())

    elif args.command == "scan":
        res = run_scanner(
            search_query=args.search,
            location=args.location,
            profile_id=args.profile,
            results_wanted=args.results,
            sites=args.sites.split(",") if args.sites else None,
        )
        print(f"\n🔍 Discovered {res['new_unique_jobs']} new jobs for {res['candidate']} ({res['location']}):")
        for j in res["jobs"]:
            print(f"- [{j.get('source_site')}] {j.get('title')} @ {j.get('company')} ({j.get('location')}) -> {j.get('url')}")

    elif args.command == "cv":
        res = generate_cv(
            profile_id=args.profile,
            target_role=args.role,
            company=args.company,
        )
        print(f"\n📄 ATS CV Generated for {res['candidate']}:")
        print(f"- HTML: {res['html_path']}")
        print(f"- Markdown: {res['markdown_path']}")
        if res.get("pdf_generated"):
            print(f"- PDF: {res['pdf_path']}")

    elif args.command == "tracker":
        if args.tracker_action == "list" or not args.tracker_action:
            apps = load_applications()
            print(f"\n📋 Tracked Applications ({len(apps)}):")
            for a in apps:
                print(f"- [{a.status.value:<12}] {a.company:<20} | {a.role:<30} | {a.date} | Score: {a.score}")
        elif args.tracker_action == "funnel":
            funnel = calculate_funnel_metrics()
            print(json.dumps(funnel, indent=2))
        elif args.tracker_action == "followup":
            fu = check_follow_up_cadence()
            print(json.dumps(fu, indent=2))
        elif args.tracker_action == "add":
            res = add_application(args.company, args.role, args.url, notes=args.notes)
            print(json.dumps(res, indent=2))
        elif args.tracker_action == "update":
            res = update_application_status(args.app_id, args.status)
            print(json.dumps(res, indent=2))

    elif args.command == "prep":
        res = generate_interview_prep(args.company, args.role, profile_id=args.profile)
        print(f"\n💡 Interview Intel saved to: {res['report_path']}\n")
        print(res["preview"])

    elif args.command == "outreach":
        res = draft_outreach(
            company=args.company,
            role=args.role,
            recipient_name=args.name,
            channel=args.channel,
            profile_id=args.profile,
        )
        print(json.dumps(res, indent=2))

    elif args.command == "apply":
        res = launch_apply_harness(args.url, profile_id=args.profile, dry_run=args.dry_run)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
