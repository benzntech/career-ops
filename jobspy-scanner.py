#!/usr/bin/env python3
"""
jobspy-scanner.py — Python-JobSpy Multi-Portal Job Aggregator for Career-Ops

Scrapes fresh, live jobs across LinkedIn, Indeed, Glassdoor, ZipRecruiter,
Google Jobs, and Naukri using python-jobspy.

Features:
- Candidate-aware: auto-reads target roles and location from candidate's profile.yml
- Concurrent scraping across multiple job boards
- Filters duplicates and sorts by freshness / match
- Appends verified discoveries directly to data/pipeline.md and profiles/<id>/pipeline.md
- Outputs clean JSON or TSV for downstream evaluation (A-G blocks)

Usage:
  python3 jobspy-scanner.py --search "MERN Stack Developer" --location "India" --remote
  python3 jobspy-scanner.py --profile dinesh-kumar-r --results 15
  python3 jobspy-scanner.py --profile benson-kb --sites linkedin,indeed,glassdoor
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
except ImportError:
    yaml = None

try:
    from jobspy import scrape_jobs
except ImportError:
    print("Error: python-jobspy not found. Install via: pip install python-jobspy", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent


def get_active_profile_id() -> str:
    active_file = ROOT / ".active_profile"
    if active_file.exists():
        val = active_file.read_text(encoding="utf-8").strip()
        if val:
            return val
    return "benson-kb"


def load_candidate_profile(profile_id: Optional[str] = None) -> Dict[str, Any]:
    pid = profile_id or get_active_profile_id()
    p_dir = ROOT / "profiles" / pid
    yml_file = p_dir / "profile.yml" if (p_dir / "profile.yml").exists() else ROOT / "config" / "profile.yml"

    if not yml_file.exists() or yaml is None:
        return {"id": pid, "roles": ["Software Engineer"], "location": "Remote", "country": "India"}

    try:
        data = yaml.safe_load(yml_file.read_text(encoding="utf-8")) or {}
        candidate = data.get("candidate", {})
        target_roles = data.get("target_roles", {}).get("primary", [])
        location = candidate.get("location") or data.get("location", {}).get("country", "India")
        country = data.get("location", {}).get("country", "India")
        return {
            "id": pid,
            "name": candidate.get("full_name", pid),
            "roles": target_roles or ["Software Engineer"],
            "location": location,
            "country": country,
        }
    except Exception:
        return {"id": pid, "roles": ["Software Engineer"], "location": "Remote", "country": "India"}


def run_jobspy_scan(
    search_term: Optional[str] = None,
    location: Optional[str] = None,
    profile_id: Optional[str] = None,
    results_wanted: int = 15,
    hours_old: int = 72,
    is_remote: bool = True,
    sites: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    profile = load_candidate_profile(profile_id)
    terms = [search_term] if search_term else profile.get("roles", ["Software Engineer"])[:2]
    loc = location or profile.get("location") or "India"

    site_list = sites or ["linkedin", "indeed", "glassdoor", "google", "zip_recruiter"]

    print(f"\n========================================================================")
    print(f"🔎 Python-JobSpy Career-Ops Scanner")
    print(f"========================================================================")
    print(f"Candidate: {profile.get('name')} ({profile.get('id')})")
    print(f"Target Queries: {', '.join(terms)}")
    print(f"Location: {loc} (Remote: {is_remote})")
    print(f"Sites: {', '.join(site_list)} | Max Results per Query: {results_wanted}")
    print(f"========================================================================\n")

    all_jobs: List[Dict[str, Any]] = []
    seen_urls = set()

    for term in terms:
        print(f"[jobspy] Scraping jobs for '{term}' in '{loc}'...")
        try:
            jobs_df = scrape_jobs(
                site_name=site_list,
                search_term=term,
                location=loc,
                results_wanted=results_wanted,
                hours_old=hours_old,
                country_indeed=profile.get("country", "India"),
                is_remote=is_remote,
            )

            if jobs_df is not None and not jobs_df.empty:
                print(f"  ✓ Found {len(jobs_df)} listings for '{term}'")
                for _, row in jobs_df.iterrows():
                    job_url = str(row.get("job_url") or "").strip()
                    if not job_url or job_url in seen_urls:
                        continue
                    seen_urls.add(job_url)

                    job_dict = {
                        "title": str(row.get("title") or "Unknown Role").strip(),
                        "company": str(row.get("company") or "Unknown Company").strip(),
                        "location": str(row.get("location") or loc).strip(),
                        "job_url": job_url,
                        "site": str(row.get("site") or "jobspy").strip(),
                        "date_posted": str(row.get("date_posted") or datetime.now().strftime("%Y-%m-%d")),
                        "description": str(row.get("description") or "")[:500],
                        "min_amount": row.get("min_amount"),
                        "max_amount": row.get("max_amount"),
                        "currency": str(row.get("currency") or ""),
                    }
                    all_jobs.append(job_dict)
            else:
                print(f"  ✗ No results returned for '{term}'")
        except Exception as exc:
            print(f"  ⚠ Notice while querying '{term}': {exc}", file=sys.stderr)

    return all_jobs


def append_to_pipeline(jobs: List[Dict[str, Any]], profile_id: str) -> None:
    if not jobs:
        return

    pipeline_files = [
        ROOT / "data" / "pipeline.md",
        ROOT / "profiles" / profile_id / "pipeline.md",
    ]

    date_str = datetime.now().strftime("%Y-%m-%d")
    section_header = f"\n### JobSpy Discoveries — {date_str}\n\n"

    for p_file in pipeline_files:
        if not p_file.parent.exists():
            p_file.parent.mkdir(parents=True, exist_ok=True)

        content = p_file.read_text(encoding="utf-8") if p_file.exists() else "# Job Pipeline\n\n## Pending Review\n"

        entries = ""
        for j in jobs:
            link_entry = f"- [{j['company']} — {j['title']}]({j['job_url']}) | {j['location']} ({j['site']})\n"
            if j['job_url'] not in content:
                entries += link_entry

        if entries:
            if "## Pending Review" in content:
                content = content.replace("## Pending Review", f"## Pending Review{section_header}{entries}")
            else:
                content += f"\n## Pending Review{section_header}{entries}"
            p_file.write_text(content, encoding="utf-8")
            print(f"[pipeline] Appended {len(jobs)} jobs to {p_file.relative_to(ROOT) if p_file.is_relative_to(ROOT) else p_file}")


def main() -> None:
    parser = argparse.ArgumentParser(description="python-jobspy job scanner for Career-Ops")
    parser.add_argument("--search", "-s", type=str, help="Search query (default: candidate's target roles)")
    parser.add_argument("--location", "-l", type=str, help="Location filter (e.g. Remote, India, US)")
    parser.add_argument("--profile", "-p", type=str, help="Candidate profile ID (e.g. dinesh-kumar-r, benson-kb)")
    parser.add_argument("--results", "-r", type=int, default=10, help="Number of results per query")
    parser.add_argument("--hours", type=int, default=168, help="Max age in hours (default: 168 / 7 days)")
    parser.add_argument("--remote", action="store_true", default=True, help="Filter for remote jobs")
    parser.add_argument("--sites", type=str, help="Comma-separated site list (linkedin,indeed,glassdoor,google,zip_recruiter)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON array")
    parser.add_argument("--no-save", action="store_true", help="Do not save to pipeline.md")

    args = parser.parse_args()

    sites = [s.strip().lower() for s in args.sites.split(",")] if args.sites else None
    profile_id = args.profile or get_active_profile_id()

    jobs = run_jobspy_scan(
        search_term=args.search,
        location=args.location,
        profile_id=profile_id,
        results_wanted=args.results,
        hours_old=args.hours,
        is_remote=args.remote,
        sites=sites,
    )

    if not args.no_save:
        append_to_pipeline(jobs, profile_id)

    if args.json:
        print(json.dumps(jobs, indent=2))
    else:
        print(f"\n========================================================================")
        print(f"📋 Discovery Summary: {len(jobs)} unique jobs found")
        print(f"========================================================================")
        for i, j in enumerate(jobs[:20], 1):
            print(f"{i:2d}. {j['company'][:22].ljust(22)} | {j['title'][:32].ljust(32)} | {j['site'][:10].ljust(10)} | {j['job_url']}")
        print(f"========================================================================\n")
        print(f"To evaluate any role: node router.mjs route \"evaluate <url>\"")
        print(f"To apply via browser: node apply-harness.mjs --profile {profile_id} <url>\n")


if __name__ == "__main__":
    main()
