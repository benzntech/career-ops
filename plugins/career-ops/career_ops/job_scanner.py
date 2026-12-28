"""Multi-Portal Job Aggregation & Discovery Engine for Career-Ops with Laya Neural Triage."""

from __future__ import annotations

import csv
import json
import logging
import os
import re
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .models import CandidateProfile, JobOpportunity
from .profile_manager import get_default_root, load_profile

logger = logging.getLogger("career_ops.scanner")

try:
    from jobspy import scrape_jobs
except ImportError:
    scrape_jobs = None


def load_scan_history(root: Optional[Path] = None) -> set[str]:
    """Load previously scanned URLs and keys to avoid duplicate discovery."""
    root_dir = root or get_default_root()
    history_file = root_dir / "data" / "scan-history.tsv"
    seen = set()
    if history_file.exists():
        for line in history_file.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if parts:
                seen.add(parts[0].strip().lower())
                if len(parts) > 1:
                    seen.add(parts[1].strip().lower())
    return seen


def record_scan_history(entries: List[JobOpportunity], root: Optional[Path] = None) -> None:
    """Record newly discovered jobs to scan history TSV."""
    root_dir = root or get_default_root()
    history_file = root_dir / "data" / "scan-history.tsv"
    history_file.parent.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with history_file.open("a", encoding="utf-8") as f:
        for job in entries:
            f.write(f"{job.url}\t{job.company} - {job.title}\t{timestamp}\n")


def append_to_pipeline_md(
    entries: List[JobOpportunity],
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
    triaged_info: Optional[Dict[str, Dict[str, Any]]] = None,
) -> None:
    """Append new job postings to pipeline.md with neural match scores."""
    root_dir = root or get_default_root()
    files_to_update = [root_dir / "data" / "pipeline.md"]
    if profile_id:
        files_to_update.append(root_dir / "profiles" / profile_id / "pipeline.md")

    date_str = datetime.now().strftime("%Y-%m-%d")
    for file_path in files_to_update:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        if not file_path.exists():
            file_path.write_text("# Sourced Job Pipeline\n\n| Date | Company | Role | Location | Match | Seniority | URL |\n|---|---|---|---|---|---|---|\n", encoding="utf-8")

        with file_path.open("a", encoding="utf-8") as f:
            for job in entries:
                info = (triaged_info or {}).get(job.url, {})
                score = info.get("triage_score", 65)
                is_pass = info.get("triage_pass", True)
                pass_label = "Pass" if is_pass else "Low Fit"
                seniority = info.get("seniority", "Mid")
                f.write(f"| {date_str} | {job.company} | {job.title} | {job.location} | {score}% ({pass_label}) | {seniority} | [{job.url}]({job.url}) |\n")


def scan_jobs_via_jobspy(
    search_terms: List[str],
    location: str = "India",
    is_remote: bool = True,
    results_wanted: int = 10,
    sites: Optional[List[str]] = None,
    hours_old: int = 72,
) -> List[JobOpportunity]:
    """Execute live scraping via python-jobspy library if installed."""
    if scrape_jobs is None:
        logger.warning("python-jobspy not installed; skipping JobSpy scan.")
        return []

    site_names = sites or ["linkedin", "indeed", "glassdoor", "google", "zip_recruiter"]
    discovered: List[JobOpportunity] = []

    for term in search_terms[:3]:
        try:
            logger.info(f"Scanning '{term}' in {location} across {site_names}...")
            jobs_df = scrape_jobs(
                site_name=site_names,
                search_term=term,
                location=location,
                results_wanted=results_wanted,
                hours_old=hours_old,
                country_indeed="India" if "india" in location.lower() else "USA",
                is_remote=is_remote,
            )

            if jobs_df is not None and not jobs_df.empty:
                for _, row in jobs_df.iterrows():
                    title = str(row.get("title", "")).strip()
                    company = str(row.get("company", "")).strip()
                    job_url = str(row.get("job_url", "")).strip()
                    loc = str(row.get("location", location)).strip()
                    desc = str(row.get("description", "")).strip()
                    site = str(row.get("site", "jobspy")).strip()

                    if not job_url or not title:
                        continue

                    company_slug = re.sub(r'[^a-zA-Z0-9]', '-', company.lower())
                    title_slug = re.sub(r'[^a-zA-Z0-9]', '-', title.lower())
                    job_id = f"{company_slug}-{title_slug}"[:40]
                    discovered.append(
                        JobOpportunity(
                            id=job_id or f"job-{int(datetime.now().timestamp())}",
                            title=title,
                            company=company or "Confidential",
                            url=job_url,
                            location=loc,
                            is_remote=is_remote or "remote" in loc.lower(),
                            description=desc,
                            source_site=site,
                        )
                    )
        except Exception as exc:
            logger.error(f"JobSpy scrape error for term '{term}': {exc}")

    return discovered


def scan_jobs_public_sources(
    search_terms: List[str],
    location: str = "India",
) -> List[JobOpportunity]:
    """Fallback scanner for public Web3 / tech job boards and APIs."""
    results: List[JobOpportunity] = []
    
    try:
        req = urllib.request.Request(
            "https://remoteok.com/api",
            headers={"User-Agent": "Career-Ops-Agent/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode())
            if isinstance(data, list):
                for item in data[1:25]:
                    if not isinstance(item, dict):
                        continue
                    title = item.get("position", "")
                    company = item.get("company", "")
                    url = item.get("url", "")
                    desc = item.get("description", "")
                    tags = item.get("tags", [])
                    
                    text_match = f"{title} {desc} {' '.join(tags)}".lower()
                    if any(t.lower() in text_match for t in search_terms):
                        company_slug = re.sub(r'[^a-zA-Z0-9]', '-', company.lower())
                        title_slug = re.sub(r'[^a-zA-Z0-9]', '-', title.lower())
                        job_id = f"{company_slug}-{title_slug}"[:40]
                        results.append(
                            JobOpportunity(
                                id=job_id,
                                title=title,
                                company=company,
                                url=url,
                                location="Remote",
                                is_remote=True,
                                description=desc[:500],
                                source_site="remoteok",
                            )
                        )
    except Exception:
        pass

    return results


def run_scanner(
    search_query: Optional[str] = None,
    location: Optional[str] = None,
    profile_id: Optional[str] = None,
    results_wanted: int = 10,
    sites: Optional[List[str]] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute complete job scan workflow with Laya neural triage and deduplication."""
    root_dir = root or get_default_root()
    cand = load_profile(profile_id, root_dir)

    search_terms = [search_query] if search_query else (cand.target_roles or ["Software Engineer"])
    loc = location or cand.location or "India"
    is_remote = "remote" in loc.lower() or "india" in loc.lower()

    history = load_scan_history(root_dir)
    discovered: List[JobOpportunity] = []

    # 1. Run JobSpy if available
    if scrape_jobs is not None:
        jobspy_res = scan_jobs_via_jobspy(
            search_terms=search_terms,
            location=loc,
            is_remote=is_remote,
            results_wanted=results_wanted,
            sites=sites,
        )
        discovered.extend(jobspy_res)

    # 2. Run Public Web3 / Remote APIs
    public_res = scan_jobs_public_sources(search_terms, loc)
    discovered.extend(public_res)

    # 3. Deduplicate
    unique_new_jobs: List[JobOpportunity] = []
    for job in discovered:
        key = job.url.lower().strip()
        name_key = f"{job.company} - {job.title}".lower().strip()
        if key not in history and name_key not in history:
            unique_new_jobs.append(job)
            history.add(key)
            history.add(name_key)

    # 4. Neural Triage & Fast Filtering with Laya
    try:
        from .evaluator import laya_triage_job
    except ImportError:
        try:
            from career_ops.evaluator import laya_triage_job
        except ImportError:
            laya_triage_job = None

    triaged_records: List[Dict[str, Any]] = []
    triaged_map: Dict[str, Dict[str, Any]] = {}

    for job in unique_new_jobs:
        job_data = job.to_dict()
        if laya_triage_job is not None:
            try:
                triage = laya_triage_job(job, cand)
                job_data["triage_score"] = triage.score
                job_data["triage_pass"] = triage.fast_pass
                job_data["triage_confidence"] = triage.confidence
                job_data["seniority"] = triage.seniority
            except Exception as exc:
                logger.debug(f"Laya triage error for {job.title}: {exc}")
                job_data["triage_score"] = 65
                job_data["triage_pass"] = True
                job_data["triage_confidence"] = 0.6
                job_data["seniority"] = "Mid"
        else:
            job_data["triage_score"] = 65
            job_data["triage_pass"] = True
            job_data["triage_confidence"] = 0.6
            job_data["seniority"] = "Mid"

        triaged_records.append(job_data)
        triaged_map[job.url] = job_data

    # Sort by triage score descending so highest match jobs rank first
    triaged_records.sort(key=lambda x: x.get("triage_score", 0), reverse=True)
    job_map = {j.url: j for j in unique_new_jobs}
    sorted_unique_jobs = [job_map[d["url"]] for d in triaged_records if d["url"] in job_map]

    # 5. Save newly discovered jobs to pipeline and history
    if sorted_unique_jobs:
        record_scan_history(sorted_unique_jobs, root_dir)
        append_to_pipeline_md(sorted_unique_jobs, cand.id, root_dir, triaged_info=triaged_map)

    return {
        "candidate": cand.full_name,
        "profile_id": cand.id,
        "search_terms": search_terms,
        "location": loc,
        "total_scanned": len(discovered),
        "new_unique_jobs": len(sorted_unique_jobs),
        "jobs": triaged_records[:15],
    }
