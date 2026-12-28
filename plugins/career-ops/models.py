"""Data models and schemas for Career-Ops Python Hermes Plugin."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class ApplicationStatus(str, Enum):
    DISCOVERED = "discovered"
    EVALUATED = "evaluated"
    APPLYING = "applying"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEWING = "interviewing"
    TECHNICAL_ASSESSMENT = "technical_assessment"
    FINAL_ROUND = "final_round"
    OFFERED = "offered"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    GHOSTED = "ghosted"


class MatchTier(str, Enum):
    TIER_1_STRONG = "Tier 1: Strong Match (90-100%)"
    TIER_2_SOLID = "Tier 2: Solid Fit (75-89%)"
    TIER_3_STRETCH = "Tier 3: Stretch / Adjacent (60-74%)"
    TIER_4_WEAK = "Tier 4: Weak Fit (<60%)"


@dataclass
class CandidateProofPoint:
    name: str
    url: str = ""
    hero_metric: str = ""
    technologies: List[str] = field(default_factory=list)


@dataclass
class CandidateArchetype:
    name: str
    level: str = "Entry/Junior"
    fit: str = "primary"
    keywords: List[str] = field(default_factory=list)


@dataclass
class CandidateProfile:
    id: str
    full_name: str
    email: str
    phone: str = ""
    location: str = "Remote"
    country: str = "India"
    city: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio_url: str = ""
    twitter: str = ""
    target_roles: List[str] = field(default_factory=list)
    archetypes: List[CandidateArchetype] = field(default_factory=list)
    headline: str = ""
    exit_story: str = ""
    superpowers: List[str] = field(default_factory=list)
    proof_points: List[CandidateProofPoint] = field(default_factory=list)
    compensation_target: str = ""
    compensation_minimum: str = ""
    compensation_currency: str = "USD"
    location_flexibility: str = "Remote"
    cv_markdown: str = ""
    raw_config: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class JobOpportunity:
    id: str
    title: str
    company: str
    url: str
    location: str = "Remote"
    is_remote: bool = True
    job_type: str = "Full-time"  # Full-time, Internship, Contract
    salary_raw: str = ""
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    currency: str = ""
    description: str = ""
    requirements: List[str] = field(default_factory=list)
    skills: List[str] = field(default_factory=list)
    source_site: str = "direct"
    posted_date: str = ""
    discovered_date: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class EvaluationBlockA:
    """Block A: Role & Opportunity Summary"""
    title: str
    company: str
    archetype: str
    seniority: str
    remote_status: str
    comp_estimate: str
    source_url: str
    one_liner_summary: str


@dataclass
class EvaluationBlockB:
    """Block B: CV Match & Evidence Matrix"""
    fit_score: int  # 0 - 100
    tier: str
    key_strengths: List[str]
    evidence_checklist: List[Dict[str, str]]  # [{"req": "...", "evidence": "...", "status": "MATCH|PARTIAL|GAP"}]
    potential_gaps: List[str]


@dataclass
class EvaluationBlockC:
    """Block C: Compensation & Market Alignment"""
    offered_range: str
    candidate_target: str
    market_benchmark: str
    verdict: str  # Above target, At target, Below floor, Unknown


@dataclass
class EvaluationBlockD:
    """Block D: Red Flags & Legitimacy Check"""
    posting_freshness: str
    ghost_job_risk: str  # Low, Medium, High
    requirements_bloat: str  # Reasonable, Bloated, Unrealistic
    red_flags: List[str]
    green_flags: List[str]
    legitimacy_score: int  # 0-100


@dataclass
class EvaluationBlockE:
    """Block E: Personalization & Positioning Strategy"""
    positioning_angle: str
    headline_tweak: str
    hero_proof_points: List[str]
    key_keywords_to_embed: List[str]


@dataclass
class EvaluationBlockF:
    """Block F: Interview Prep & STAR Story Mapping"""
    likely_technical_questions: List[str]
    likely_behavioral_questions: List[str]
    star_story_anchors: List[Dict[str, str]]


@dataclass
class EvaluationBlockG:
    """Block G: Actionable Verdict & Next Steps"""
    verdict: str  # "APPLY_NOW", "APPLY_WITH_TAILORING", "REACH_OUT_FIRST", "SKIP", "STRETCH"
    priority: str  # High, Medium, Low
    recommended_cv_archetype: str
    cover_letter_recommended: bool
    action_items: List[str]


@dataclass
class EvaluationReport:
    candidate_id: str
    candidate_name: str
    job: JobOpportunity
    fit_score: int
    verdict: str
    block_a: EvaluationBlockA
    block_b: EvaluationBlockB
    block_c: EvaluationBlockC
    block_d: EvaluationBlockD
    block_e: EvaluationBlockE
    block_f: EvaluationBlockF
    block_g: EvaluationBlockG
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def to_markdown(self) -> str:
        md = []
        md.append(f"# Job Evaluation: {self.job.title} at {self.job.company}")
        md.append(f"**Candidate:** {self.candidate_name} (`{self.candidate_id}`) | **Date:** {self.created_at}")
        md.append(f"**Fit Score:** {self.fit_score}/100 ({self.block_b.tier}) | **Verdict:** {self.verdict}\n")
        md.append("---\n")

        # Block A
        md.append("## Block A: Role & Opportunity Summary")
        md.append(f"- **Role:** {self.block_a.title}")
        md.append(f"- **Company:** {self.block_a.company}")
        md.append(f"- **Target Archetype:** {self.block_a.archetype}")
        md.append(f"- **Seniority Level:** {self.block_a.seniority}")
        md.append(f"- **Work Model:** {self.block_a.remote_status}")
        md.append(f"- **Compensation:** {self.block_a.comp_estimate}")
        md.append(f"- **Posting URL:** {self.block_a.source_url}")
        md.append(f"\n> {self.block_a.one_liner_summary}\n")

        # Block B
        md.append("## Block B: CV Match & Evidence Matrix")
        md.append(f"**Overall Fit Score:** {self.block_b.fit_score}/100 — *{self.block_b.tier}*\n")
        md.append("### Requirement vs Candidate Evidence:")
        for item in self.block_b.evidence_checklist:
            icon = "✅" if item.get("status") == "MATCH" else ("⚠️" if item.get("status") == "PARTIAL" else "❌")
            md.append(f"- {icon} **Req:** {item.get('req')}")
            md.append(f"  *Evidence:* {item.get('evidence', 'None recorded')}")

        if self.block_b.key_strengths:
            md.append("\n**Key Strengths:**")
            for s in self.block_b.key_strengths:
                md.append(f"- {s}")

        if self.block_b.potential_gaps:
            md.append("\n**Identified Gaps / Mitigation:**")
            for g in self.block_b.potential_gaps:
                md.append(f"- {g}")

        # Block C
        md.append("\n## Block C: Compensation & Market Alignment")
        md.append(f"- **Offered / Estimated Range:** {self.block_c.offered_range}")
        md.append(f"- **Candidate Target:** {self.block_c.candidate_target}")
        md.append(f"- **Market Benchmark:** {self.block_c.market_benchmark}")
        md.append(f"- **Alignment Verdict:** {self.block_c.verdict}\n")

        # Block D
        md.append("## Block D: Red Flags & Legitimacy Check")
        md.append(f"- **Posting Freshness:** {self.block_d.posting_freshness}")
        md.append(f"- **Ghost Job Risk:** {self.block_d.ghost_job_risk}")
        md.append(f"- **Requirements Scope:** {self.block_d.requirements_bloat}")
        md.append(f"- **Legitimacy Score:** {self.block_d.legitimacy_score}/100")
        if self.block_d.red_flags:
            md.append("\n**Red Flags:**")
            for rf in self.block_d.red_flags:
                md.append(f"- 🚩 {rf}")
        if self.block_d.green_flags:
            md.append("\n**Green Flags:**")
            for gf in self.block_d.green_flags:
                md.append(f"- 🟢 {gf}")

        # Block E
        md.append("\n## Block E: Personalization & Positioning Strategy")
        md.append(f"**Recommended Positioning Angle:** {self.block_e.positioning_angle}\n")
        md.append(f"**Headline Tweak:** `{self.block_e.headline_tweak}`\n")
        if self.block_e.hero_proof_points:
            md.append("**Hero Proof Points to Feature:**")
            for hp in self.block_e.hero_proof_points:
                md.append(f"- 🎯 {hp}")
        if self.block_e.key_keywords_to_embed:
            md.append(f"\n**ATS Keywords to Embed:** {', '.join(self.block_e.key_keywords_to_embed)}")

        # Block F
        md.append("\n## Block F: Interview Prep & STAR Story Anchors")
        if self.block_f.star_story_anchors:
            md.append("### STAR Story Alignment:")
            for star in self.block_f.star_story_anchors:
                md.append(f"- **{star.get('theme', 'Core Competency')}:** {star.get('story')}")

        if self.block_f.likely_technical_questions:
            md.append("\n### High-Probability Technical Questions:")
            for q in self.block_f.likely_technical_questions:
                md.append(f"- 💡 {q}")

        # Block G
        md.append("\n## Block G: Actionable Recommendation & Verdict")
        md.append(f"### Final Verdict: **{self.block_g.verdict}** (Priority: {self.block_g.priority})")
        md.append(f"- **Recommended CV Archetype:** {self.block_g.recommended_cv_archetype}")
        md.append(f"- **Cover Letter Required:** {'Yes' if self.block_g.cover_letter_recommended else 'Optional'}")
        md.append("\n**Next Action Steps:**")
        for act in self.block_g.action_items:
            md.append(f"1. {act}")

        return "\n".join(md)


@dataclass
class ApplicationEntry:
    id: str
    date: str
    company: str
    role: str
    location: str = "Remote"
    fit_tier: str = "primary"
    score: str = "85"
    status: ApplicationStatus = ApplicationStatus.APPLIED
    url: str = ""
    notes: str = ""
    salary_offered: str = ""
    contact_person: str = ""
    follow_up_date: str = ""
    updated_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d"))

    def to_tsv_row(self) -> str:
        return f"{self.id}\t{self.date}\t{self.company}\t{self.role}\t{self.location}\t{self.fit_tier}\t{self.score}\t{self.status.value if isinstance(self.status, ApplicationStatus) else self.status}\t{self.url}\t{self.notes}"

    @classmethod
    def from_tsv_row(cls, row_str: str, headers: Optional[List[str]] = None) -> "ApplicationEntry":
        cols = row_str.strip().split("\t")
        if headers:
            data = {headers[i]: cols[i] if i < len(cols) else "" for i in range(len(headers))}
            return cls(
                id=data.get("ID") or data.get("id") or cols[0],
                date=data.get("Date") or data.get("date") or (cols[1] if len(cols) > 1 else ""),
                company=data.get("Company") or data.get("company") or (cols[2] if len(cols) > 2 else ""),
                role=data.get("Role") or data.get("role") or (cols[3] if len(cols) > 3 else ""),
                location=data.get("Location") or data.get("location") or (cols[4] if len(cols) > 4 else "Remote"),
                fit_tier=data.get("Fit") or data.get("fit") or (cols[5] if len(cols) > 5 else "primary"),
                score=data.get("Score") or data.get("score") or (cols[6] if len(cols) > 6 else ""),
                status=ApplicationStatus(data.get("Status", cols[7] if len(cols) > 7 else "applied").lower()) if data.get("Status") in [e.value for e in ApplicationStatus] else ApplicationStatus.APPLIED,
                url=data.get("URL") or data.get("url") or (cols[8] if len(cols) > 8 else ""),
                notes=data.get("Notes") or data.get("notes") or (cols[9] if len(cols) > 9 else ""),
            )
        return cls(
            id=cols[0] if len(cols) > 0 else "",
            date=cols[1] if len(cols) > 1 else "",
            company=cols[2] if len(cols) > 2 else "",
            role=cols[3] if len(cols) > 3 else "",
            location=cols[4] if len(cols) > 4 else "Remote",
            fit_tier=cols[5] if len(cols) > 5 else "primary",
            score=cols[6] if len(cols) > 6 else "",
            status=ApplicationStatus.APPLIED,
            url=cols[8] if len(cols) > 8 else "",
            notes=cols[9] if len(cols) > 9 else "",
        )


@dataclass
class StarStory:
    id: str
    title: str
    category: str  # Technical, Leadership, Conflict, Optimization, Delivery
    situation: str
    task: str
    action: str
    result: str
    reflection: str = ""
    technologies: List[str] = field(default_factory=list)
    applicable_questions: List[str] = field(default_factory=list)
