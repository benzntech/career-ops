"""7-Block (A-G) Job Description Evaluation Engine for Career-Ops Python Plugin."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    CandidateProfile,
    EvaluationBlockA,
    EvaluationBlockB,
    EvaluationBlockC,
    EvaluationBlockD,
    EvaluationBlockE,
    EvaluationBlockF,
    EvaluationBlockG,
    EvaluationReport,
    JobOpportunity,
    MatchTier,
)
from .profile_manager import get_default_root, load_profile


def extract_keywords_from_text(text: str) -> List[str]:
    """Extract common tech skills and domain terms from text."""
    common_skills = [
        "python", "javascript", "typescript", "react", "react.js", "node", "node.js",
        "express", "mongodb", "postgresql", "mysql", "sql", "redis", "fastapi", "django",
        "flask", "docker", "kubernetes", "aws", "gcp", "azure", "git", "ci/cd",
        "graphql", "rest", "restful", "tailwind", "next.js", "solidity", "web3",
        "blockchain", "ethereum", "smart contracts", "rust", "go", "golang", "java",
        "spring boot", "c++", "c#", ".net", "machine learning", "pytorch", "tensorflow",
        "ai", "llm", "agents", "langchain", "prompt engineering", "microservices",
        "jwt", "oauth", "html", "css", "kafka", "rabbitmq", "celery", "linux",
    ]
    text_lower = text.lower()
    found = []
    for skill in common_skills:
        # Match word boundaries
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, text_lower):
            found.append(skill)
    return list(dict.fromkeys(found))


def parse_job_opportunity(raw_text_or_url: str) -> JobOpportunity:
    """Parse raw text or URL into a structured JobOpportunity model."""
    lines = [l.strip() for l in raw_text_or_url.strip().splitlines() if l.strip()]
    title = "Software Engineer"
    company = "Target Company"
    url = ""
    location = "Remote"
    is_remote = True

    # If it's a single line URL
    if len(lines) == 1 and ("http://" in lines[0] or "https://" in lines[0]):
        url = lines[0]
        # Infer company or title from url slug
        slug = url.split("/")[-1].split("?")[0].replace("-", " ")
        if slug:
            title = slug.title()
        return JobOpportunity(
            id=f"job-{int(datetime.now().timestamp())}",
            title=title,
            company=company,
            url=url,
            location=location,
            is_remote=is_remote,
            description=raw_text_or_url,
        )

    # Simple heuristic extraction from structured JD text
    description = raw_text_or_url
    for i, line in enumerate(lines[:10]):
        line_l = line.lower()
        if "http://" in line or "https://" in line:
            url = line
        elif any(k in line_l for k in ["role:", "title:", "position:"]):
            title = line.split(":", 1)[1].strip()
        elif any(k in line_l for k in ["company:", "organization:"]):
            company = line.split(":", 1)[1].strip()
        elif any(k in line_l for k in ["location:", "workplace:"]):
            location = line.split(":", 1)[1].strip()
            is_remote = "remote" in location.lower()
        elif i == 0 and len(line) < 80 and not line.startswith("#"):
            title = line

    skills = extract_keywords_from_text(raw_text_or_url)
    
    # Extract requirements lines
    reqs = []
    in_req_section = False
    for line in lines:
        line_l = line.lower()
        if any(h in line_l for h in ["requirements", "qualifications", "what you need", "what we look for", "skills needed"]):
            in_req_section = True
            continue
        if in_req_section:
            if line.startswith("#") or (line.endswith(":") and len(line) < 30):
                in_req_section = False
            elif line.startswith("-") or line.startswith("*") or line.startswith("•"):
                reqs.append(line.lstrip("-*• ").strip())

    if not reqs:
        # Fallback to key bullet points
        reqs = [l.lstrip("-*• ").strip() for l in lines if l.startswith("-") or l.startswith("•")][:6]

    job_id = f"{re.sub(r'[^a-zA-Z0-9]', '-', company.lower())}-{re.sub(r'[^a-zA-Z0-9]', '-', title.lower())}"[:40]
    return JobOpportunity(
        id=job_id or f"job-{int(datetime.now().timestamp())}",
        title=title,
        company=company,
        url=url or f"https://jobs.example.com/{job_id}",
        location=location,
        is_remote=is_remote,
        description=description,
        requirements=reqs,
        skills=skills,
    )


_LAYA_TRIAGE_INSTANCE = None


class TriageResult:
    """Structured result returned by Laya System 1 neural triage."""

    def __init__(
        self,
        enabled: bool = True,
        tier: str = "solid",
        score: int = 70,
        fast_pass: bool = True,
        confidence: float = 0.8,
        seniority: str = "Mid",
        has_red_flags: bool = False,
        probabilities: Optional[Dict[str, float]] = None,
    ):
        self.enabled = enabled
        self.tier = tier
        self.score = score
        self.fast_pass = fast_pass
        self.confidence = confidence
        self.seniority = seniority
        self.has_red_flags = has_red_flags
        self.probabilities = probabilities or {}

    def __getitem__(self, item: str) -> Any:
        return getattr(self, item)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "tier": self.tier,
            "score": self.score,
            "fast_pass": self.fast_pass,
            "confidence": self.confidence,
            "seniority": self.seniority,
            "has_red_flags": self.has_red_flags,
            "probabilities": self.probabilities,
        }


class LayaJobTriage:
    """Local, sub-40ms System 1 evaluator for high-throughput job screening and calibration."""

    def __init__(self, device: Optional[str] = None):
        try:
            from .laya_engine import get_laya_agent
            self.agent = get_laya_agent()
        except ImportError:
            try:
                from career_ops.laya_engine import get_laya_agent
                self.agent = get_laya_agent()
            except ImportError:
                self.agent = None

    @classmethod
    def get_instance(cls) -> Optional["LayaJobTriage"]:
        global _LAYA_TRIAGE_INSTANCE
        if _LAYA_TRIAGE_INSTANCE is None:
            inst = cls()
            if inst.agent is not None:
                _LAYA_TRIAGE_INSTANCE = inst
            else:
                _LAYA_TRIAGE_INSTANCE = False
        return _LAYA_TRIAGE_INSTANCE if _LAYA_TRIAGE_INSTANCE is not False else None

    def triage(
        self,
        job_input: Union[str, JobOpportunity],
        candidate_input: Union[str, CandidateProfile],
    ) -> TriageResult:
        if isinstance(candidate_input, CandidateProfile):
            cand_str = f"Candidate: {candidate_input.full_name}. Target Roles: {', '.join(candidate_input.target_roles)}. Skills: {', '.join(candidate_input.superpowers)}."
        else:
            cand_str = str(candidate_input)

        if isinstance(job_input, JobOpportunity):
            reqs_str = ", ".join(job_input.requirements)
            j_str = f"Job: {job_input.title} at {job_input.company}. Location: {job_input.location}. Description: {job_input.description} Requirements: {reqs_str}"
        else:
            j_str = str(job_input)

        state = {
            "candidate": cand_str[:1000],
            "job": j_str[:2000],
        }
        questions = {
            "fit_tier": {
                "type": "choice",
                "instructions": "Rate how well this candidate matches the job role, tech stack, and responsibilities.",
                "criteria": {
                    "strong": "85-100%: Strong direct match in stack and seniority",
                    "solid": "70-84%: Solid match with minor learnable gaps",
                    "stretch": "50-69%: Growth role with adjacent transferable skills",
                    "weak": "Under 50%: Poor match, different discipline or level",
                },
            },
            "seniority": {
                "type": "choice",
                "instructions": "What is the expected seniority level for this job?",
                "criteria": {
                    "junior": "Entry level, Junior, Graduate, Associate, Intern",
                    "mid": "Mid-level, Software Engineer (2-4 yrs)",
                    "senior": "Senior Engineer, Tech Lead (5+ yrs)",
                    "lead": "Staff, Principal, Engineering Manager, Director",
                },
            },
            "red_flags": {
                "type": "choice",
                "instructions": "Does this job description show signs of ghost posting, deceptive compensation, or unrealistic requirements?",
                "criteria": {
                    "clean": "Standard legitimate job posting",
                    "flagged": "Unrealistic scope, ambiguous expectations, or high risk",
                },
            },
        }
        try:
            res = self.agent.predict(state, questions)
            ans = res.get("answers", {})
            tier_choice = ans.get("fit_tier", {}).get("choice", "solid")
            tier_probs = ans.get("fit_tier", {}).get("probs") or ans.get("fit_tier", {}).get("probabilities") or {}
            seniority_choice = ans.get("seniority", {}).get("choice", "mid")
            red_flag_choice = ans.get("red_flags", {}).get("choice", "clean")
            conf = float(ans.get("fit_tier", {}).get("confidence", 0.8))

            tier_scores = {"strong": 90, "solid": 78, "stretch": 60, "weak": 40}
            calc_score = tier_scores.get(tier_choice, 70)
            is_fast_pass = (tier_choice in ["strong", "solid", "stretch"]) and (red_flag_choice != "flagged")

            seniority_map = {"junior": "Junior", "mid": "Mid", "senior": "Senior", "lead": "Staff/Lead"}
            sen_str = seniority_map.get(seniority_choice, "Mid")

            return TriageResult(
                enabled=True,
                tier=tier_choice,
                score=calc_score,
                fast_pass=is_fast_pass,
                confidence=conf,
                seniority=sen_str,
                has_red_flags=(red_flag_choice == "flagged"),
                probabilities=tier_probs,
            )
        except Exception:
            return TriageResult(
                enabled=False,
                tier="solid",
                score=65,
                fast_pass=True,
                confidence=0.5,
                seniority="Mid",
                has_red_flags=False,
            )


def laya_triage_job(
    job_input: Union[str, JobOpportunity],
    candidate_input: Union[str, CandidateProfile],
) -> TriageResult:
    """Helper to run fast Laya System 1 triage on a single job."""
    triage_inst = LayaJobTriage.get_instance()
    if triage_inst:
        return triage_inst.triage(job_input, candidate_input)
    return TriageResult(
        enabled=False,
        tier="solid",
        score=65,
        fast_pass=True,
        confidence=0.5,
        seniority="Mid",
        has_red_flags=False,
    )


def evaluate_job(
    job_input: str | JobOpportunity,
    candidate: Optional[CandidateProfile] = None,
    profile_id: Optional[str] = None,
    root: Optional[Path] = None,
) -> EvaluationReport:
    """Run full 7-Block (A-G) Evaluation on a job description for a candidate."""
    root_dir = root or get_default_root()
    cand = candidate or load_profile(profile_id, root_dir)

    job = job_input if isinstance(job_input, JobOpportunity) else parse_job_opportunity(job_input)

    # 1. Match skills and requirements against CV
    candidate_skills = extract_keywords_from_text(cand.cv_markdown + " " + " ".join(cand.superpowers) + " " + " ".join(cand.target_roles))
    
    matched_skills = [s for s in job.skills if s in candidate_skills]
    missing_skills = [s for s in job.skills if s not in candidate_skills]

    # Run Laya System 1 Triage
    cand_summary = f"{cand.full_name} | Roles: {', '.join(cand.target_roles)} | Skills: {', '.join(candidate_skills[:12])}"
    laya_eval = laya_triage_job(job.description, cand_summary)

    # Calculate Fit Score
    skill_coverage = len(matched_skills) / max(1, len(job.skills))
    
    # Check title alignment
    title_match = any(role.lower() in job.title.lower() or job.title.lower() in role.lower() for role in cand.target_roles)
    
    base_score = int(skill_coverage * 60)
    if title_match:
        base_score += 25
    else:
        base_score += 10

    if cand.superpowers:
        base_score += 10

    # Calibrate fit score with Laya neural probabilities if enabled
    if laya_eval.get("enabled"):
        tier_scores = {"strong": 93, "solid": 80, "stretch": 65, "weak": 45}
        laya_target = tier_scores.get(laya_eval.get("tier", "solid"), 75)
        # 40% keyword coverage + 60% neural calibrated judgment
        fit_score = int(0.40 * base_score + 0.60 * laya_target)
    else:
        fit_score = min(98, max(35, base_score))

    fit_score = min(98, max(35, fit_score))

    # Match Tier
    if fit_score >= 90:
        tier = MatchTier.TIER_1_STRONG.value
    elif fit_score >= 75:
        tier = MatchTier.TIER_2_SOLID.value
    elif fit_score >= 60:
        tier = MatchTier.TIER_3_STRETCH.value
    else:
        tier = MatchTier.TIER_4_WEAK.value

    # Build Evidence Matrix
    evidence_checklist: List[Dict[str, str]] = []
    for req in (job.requirements[:6] if job.requirements else [f"Proficiency in {s}" for s in job.skills[:4]]):
        req_skills = extract_keywords_from_text(req)
        matched_in_req = [s for s in req_skills if s in candidate_skills]
        if matched_in_req:
            status = "MATCH"
            evidence = f"Hands-on experience with {', '.join(matched_in_req)} demonstrated in candidate portfolio & projects."
        elif not req_skills:
            status = "MATCH"
            evidence = "Aligns with core engineering background and project experience."
        else:
            status = "PARTIAL"
            evidence = f"Adjacent experience; transferable fundamentals from {', '.join(candidate_skills[:3])}."
        
        evidence_checklist.append({
            "req": req,
            "evidence": evidence,
            "status": status,
        })

    key_strengths = []
    if matched_skills:
        key_strengths.append(f"Strong overlap in core stack: {', '.join(matched_skills[:5])}")
    if cand.proof_points:
        key_strengths.append(f"Direct project evidence: {cand.proof_points[0].name} ({cand.proof_points[0].hero_metric})")
    if cand.superpowers:
        key_strengths.append(f"Signature strength: {cand.superpowers[0]}")

    potential_gaps = []
    if missing_skills:
        potential_gaps.append(f"Secondary tools mentioned: {', '.join(missing_skills[:4])} — position as quick learner.")

    # Block A
    target_arch = cand.archetypes[0].name if cand.archetypes else cand.target_roles[0] if cand.target_roles else "Software Engineer"
    seniority_map = {"junior": "Junior / Associate", "mid": "Mid-Level", "senior": "Senior", "lead": "Lead / Staff"}
    detected_seniority = seniority_map.get(laya_eval.get("seniority")) if laya_eval.get("enabled") else None
    if not detected_seniority:
        detected_seniority = "Entry / Junior" if any(w in job.title.lower() for w in ["intern", "junior", "entry", "associate"]) else "Mid-Level"

    block_a = EvaluationBlockA(
        title=job.title,
        company=job.company,
        archetype=target_arch,
        seniority=detected_seniority,
        remote_status="Remote" if job.is_remote else job.location,
        comp_estimate=cand.compensation_target or "Competitive / Market Standard",
        source_url=job.url,
        one_liner_summary=f"{job.title} opportunity at {job.company} requiring {', '.join(job.skills[:4]) or 'modern software engineering skills'}.",
    )

    # Block B
    block_b = EvaluationBlockB(
        fit_score=fit_score,
        tier=tier,
        key_strengths=key_strengths,
        evidence_checklist=evidence_checklist,
        potential_gaps=potential_gaps,
    )

    # Block C
    block_c = EvaluationBlockC(
        offered_range=job.salary_raw or "Not disclosed in posting",
        candidate_target=cand.compensation_target or "Market Rate",
        market_benchmark=f"Standard {block_a.seniority} compensation for {cand.country}",
        verdict="Aligned with candidate expectations" if fit_score >= 70 else "Verify during initial screening",
    )

    # Block D
    red_flags = []
    green_flags = ["Clear role expectations and tech stack specified"]
    if not job.description or len(job.description) < 150:
        red_flags.append("Sparse job description; verify actual team responsibilities")
    if not job.salary_raw:
        green_flags.append("Standard ATS posting without deceptive compensation claims")
    if laya_eval.get("enabled"):
        if laya_eval.get("has_red_flags"):
            red_flags.append("Laya System 1 flagged potential unrealistic scope, ghost posting, or churn risk")
        else:
            green_flags.append("Laya neural assessment: Standard legitimate engineering requirements")

    block_d = EvaluationBlockD(
        posting_freshness="Active / Recently Verified",
        ghost_job_risk="Low" if not laya_eval.get("has_red_flags") else "Elevated",
        requirements_bloat="Reasonable" if len(job.requirements) <= 8 else "Slightly Bloated",
        red_flags=red_flags,
        green_flags=green_flags,
        legitimacy_score=(92 if not red_flags else 74),
    )

    # Block E
    positioning_angle = f"Position {cand.full_name} as a practical builder specialized in {', '.join(matched_skills[:3]) or target_arch} with proven project delivery."
    headline_tweak = f"{cand.full_name} | {job.title} | {', '.join(matched_skills[:4]) or 'Full-Stack Software Engineer'}"
    hero_proof_points = [f"{pp.name}: {pp.hero_metric}" for pp in cand.proof_points[:2]]
    if not hero_proof_points and cand.superpowers:
        hero_proof_points = cand.superpowers[:2]

    block_e = EvaluationBlockE(
        positioning_angle=positioning_angle,
        headline_tweak=headline_tweak,
        hero_proof_points=hero_proof_points,
        key_keywords_to_embed=matched_skills[:8] or job.skills[:6],
    )

    # Block F
    likely_tech = [
        f"Explain your architecture and design decisions when building with {matched_skills[0] if matched_skills else 'your core tech stack'}.",
        f"How do you handle API performance, error handling, and state management in production applications?",
        f"Describe your debugging workflow when diagnosing asynchronous or database bottlenecks.",
    ]
    likely_behav = [
        "Tell me about a complex project where you had to quickly learn an unfamiliar library or framework.",
        "How do you prioritize deliverables when facing tight deadlines or ambiguous requirements?",
    ]
    star_story_anchors = [
        {"theme": "Technical Problem Solving", "story": cand.proof_points[0].hero_metric if cand.proof_points else "Delivered scalable feature with automated test suite."},
        {"theme": "Full-Lifecycle Execution", "story": cand.exit_story[:120] if cand.exit_story else "Built full-stack end-to-end platform with authentication and database."},
    ]

    block_f = EvaluationBlockF(
        likely_technical_questions=likely_tech,
        likely_behavioral_questions=likely_behav,
        star_story_anchors=star_story_anchors,
    )

    # Block G
    if fit_score >= 85:
        verdict = "APPLY_NOW"
        priority = "High"
    elif fit_score >= 70:
        verdict = "APPLY_WITH_TAILORING"
        priority = "Medium"
    else:
        verdict = "REACH_OUT_FIRST"
        priority = "Low"

    action_items = [
        f"Generate tailored ATS CV highlighting {', '.join(matched_skills[:3]) or 'core project metrics'}.",
        f"Submit application via company portal or stealth browser harness ({job.url}).",
        f"Send targeted LinkedIn note to engineering manager / recruiter highlighting proof points.",
    ]

    block_g = EvaluationBlockG(
        verdict=verdict,
        priority=priority,
        recommended_cv_archetype=target_arch,
        cover_letter_recommended=fit_score < 90,
        action_items=action_items,
    )

    report = EvaluationReport(
        candidate_id=cand.id,
        candidate_name=cand.full_name,
        job=job,
        fit_score=fit_score,
        verdict=verdict,
        block_a=block_a,
        block_b=block_b,
        block_c=block_c,
        block_d=block_d,
        block_e=block_e,
        block_f=block_f,
        block_g=block_g,
    )

    # Auto-save report to candidate's reports directory and root reports directory
    try:
        report_filename = f"{datetime.now().strftime('%Y%m%d')}-{job.id}.md"
        report_md = report.to_markdown()

        # Save to candidate profile directory
        profile_reports_dir = root_dir / "profiles" / cand.id / "reports"
        profile_reports_dir.mkdir(parents=True, exist_ok=True)
        (profile_reports_dir / report_filename).write_text(report_md, encoding="utf-8")

        # Save to global reports directory
        global_reports_dir = root_dir / "reports"
        global_reports_dir.mkdir(parents=True, exist_ok=True)
        (global_reports_dir / report_filename).write_text(report_md, encoding="utf-8")
    except Exception:
        pass

    return report
