"""Automated Test Suite for Career-Ops Hermes Python Plugin with Laya Intelligence."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Add plugins/career-ops parent to sys.path
plugin_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(plugin_dir.parent))

from career_ops.apply_harness import LayaScreeningAssistant, answer_screening_questions, prepare_application_data
from career_ops.cv_generator import generate_cv, tailor_cv_markdown
from career_ops.evaluator import evaluate_job, laya_triage_job, parse_job_opportunity
from career_ops.interview_prep import LayaStoryRanker, add_star_story, generate_interview_prep, load_story_bank
from career_ops.job_scanner import run_scanner
from career_ops.models import ApplicationStatus, CandidateProfile, JobOpportunity
from career_ops.outreach import LayaOutreachSelector, draft_outreach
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


class MockHermesContext:
    def __init__(self):
        self.tools = {}
        self.commands = {}
        self.config = {"career_ops_root": str(plugin_dir.parent.parent)}

    def register_tool(self, name, toolset, schema, handler, description):
        self.tools[name] = {
            "toolset": toolset,
            "schema": schema,
            "handler": handler,
            "description": description,
        }

    def register_command(self, name, handler, description, args_hint=""):
        self.commands[name] = {
            "handler": handler,
            "description": description,
            "args_hint": args_hint,
        }


def test_plugin_registration():
    print("Testing Hermes Plugin Registration...")
    from career_ops import register

    ctx = MockHermesContext()
    register(ctx)
    assert len(ctx.tools) >= 15, f"Expected >= 15 tools registered, got {len(ctx.tools)}"
    assert len(ctx.commands) >= 5, f"Expected >= 5 commands registered, got {len(ctx.commands)}"
    assert "career_ops_evaluate_job" in ctx.tools
    assert "career_ops_generate_cv" in ctx.tools
    assert "career_ops_list_profiles" in ctx.tools
    print(f"✅ Plugin Registration Passed: {len(ctx.tools)} tools, {len(ctx.commands)} slash commands registered.")


def test_profile_management():
    print("\nTesting Profile Management...")
    profiles = list_profiles()
    assert len(profiles) >= 1, "At least 1 candidate profile should exist"
    active_id = get_active_profile_id()
    print(f"Active Profile: {active_id}")

    profile = load_profile(active_id)
    assert profile.full_name, "Candidate full name must not be empty"
    assert len(profile.target_roles) > 0, "Target roles must not be empty"
    print(f"✅ Candidate Profile Loaded: {profile.full_name} | Roles: {profile.target_roles}")

    val = validate_profile(active_id)
    print(f"✅ Profile Validation: Valid={val['valid']}, Issues={val['issues']}, Warnings={val['warnings']}")


def test_job_evaluation():
    print("\nTesting 7-Block (A-G) Job Evaluation Engine with Laya...")
    sample_jd = """
Role: Full Stack React/Node Developer Intern
Company: Acme Tech Innovations
Location: Remote (India)
Compensation: ₹15,000 - ₹25,000 / month

About the Role:
We are looking for an ambitious Full Stack Developer Intern to join our core engineering team.

Responsibilities:
- Build responsive UI features using React.js and Tailwind CSS
- Develop and maintain RESTful APIs with Node.js and Express
- Integrate MongoDB database and handle JWT token authentication
- Write clean, modular, and maintainable code

Requirements:
- Hands-on experience with React, Node.js, Express, and MongoDB (MERN)
- Knowledge of REST APIs, Postman, and Git version control
- Familiarity with JWT authentication and secure backend flows
- Strong problem solving and communication skills
"""
    report = evaluate_job(sample_jd)
    assert report.fit_score >= 60, f"Expected strong fit score for MERN candidate, got {report.fit_score}"
    assert report.verdict in ["APPLY_NOW", "APPLY_WITH_TAILORING"]
    assert len(report.block_b.evidence_checklist) >= 3
    print(f"✅ Evaluation Complete: Score={report.fit_score}/100 | Tier={report.block_b.tier} | Verdict={report.verdict}")
    print(f"✅ Block A Summary: {report.block_a.one_liner_summary}")
    print(f"✅ Block E Positioning Angle: {report.block_e.positioning_angle}")


def test_cv_generation():
    print("\nTesting ATS CV Generation...")
    res = generate_cv(target_role="Full Stack Developer Intern", company="Acme Tech")
    assert res["success"] is True
    assert Path(res["html_path"]).exists()
    assert Path(res["markdown_path"]).exists()
    print(f"✅ ATS CV Generated Successfully: HTML at {res['html_path']}")


def test_tracker_and_funnel():
    print("\nTesting Application Tracker & Funnel Metrics...")
    apps = load_applications()
    print(f"Loaded {len(apps)} existing applications from tracker.")

    funnel = calculate_funnel_metrics()
    print(f"✅ Funnel Metrics: {funnel['funnel']} | Rates: {funnel['rates']}")

    fu = check_follow_up_cadence()
    print(f"✅ Follow-up Cadence: Pending Follow-ups={fu['pending_followups_count']}")


def test_interview_prep_and_outreach():
    print("\nTesting Interview Prep & Outreach Generator...")
    prep = generate_interview_prep("Acme Tech", "Full Stack Developer Intern")
    assert prep["success"] is True
    assert Path(prep["report_path"]).exists()
    print(f"✅ Interview Intel generated at: {prep['report_path']}")

    outreach = draft_outreach(
        company="Acme Tech",
        role="Full Stack Developer Intern",
        recipient_name="Sarah Miller",
        recipient_title="Technical Recruiter",
        channel="auto",
    )
    assert outreach["selected_channel"] in ["linkedin_note", "cold_email", "linkedin_inmail"]
    if outreach.get("selected_channel") == "linkedin_note":
        assert outreach["char_count"] <= 300
        print(f"✅ Auto-Channel Outreach ({outreach['selected_channel']}): {outreach['message']}")
    else:
        assert "body" in outreach
        print(f"✅ Auto-Channel Outreach ({outreach['selected_channel']}): Subject: {outreach.get('subject')}")

    note_outreach = draft_outreach(
        company="Acme Tech",
        role="Full Stack Developer Intern",
        recipient_name="Sarah Miller",
        channel="linkedin_note",
    )
    assert note_outreach["char_count"] <= 300
    print(f"✅ Explicit LinkedIn Note ({note_outreach['char_count']} chars): {note_outreach['message']}")


def test_laya_screening_and_choices():
    print("\nTesting Laya Screening Question Engine & Choice Selector...")
    # 1. Plain questions
    answers = answer_screening_questions([
        "Are you legally authorized to work in India?",
        "Will you require visa sponsorship now or in the future?",
        "What is your expected compensation?",
    ], company="Acme Tech", role="Full Stack Developer")
    
    assert "Yes" in answers["Are you legally authorized to work in India?"]
    assert "No" in answers["Will you require visa sponsorship now or in the future?"]
    print(f"✅ Binary Screening Answers: {answers}")

    # 2. Multiple choice question
    mc_questions = {
        "What is your highest level of completed education?": [
            "Bachelor's Degree",
            "Master's Degree",
            "Doctorate / PhD",
            "High School",
        ]
    }
    mc_answers = answer_screening_questions(mc_questions)
    assert mc_answers["What is your highest level of completed education?"] in [
        "Bachelor's Degree",
        "Master's Degree",
    ]
    print(f"✅ Multiple Choice Selection: {mc_answers}")


def test_laya_job_triage():
    print("\nTesting Laya Neural Job Triage...")
    active_id = get_active_profile_id()
    cand = load_profile(active_id)
    job = JobOpportunity(
        id="test-job-1",
        title="Full Stack React Engineer",
        company="FastScale Tech",
        url="https://fastscale.io/jobs/1",
        location="Remote",
        description="Looking for a React and Node.js developer to build modern web applications with REST APIs and MongoDB.",
    )
    triage = laya_triage_job(job, cand)
    assert triage.score >= 50
    assert triage.fast_pass is True
    print(f"✅ Laya Triage Result: Score={triage.score}, Pass={triage.fast_pass}, Seniority={triage.seniority}, Confidence={triage.confidence:.2f}")


if __name__ == "__main__":
    print("========================================================================")
    print("🚀 RUNNING CAREER-OPS HERMES PYTHON PLUGIN TEST SUITE")
    print("========================================================================")
    test_plugin_registration()
    test_profile_management()
    test_job_evaluation()
    test_cv_generation()
    test_tracker_and_funnel()
    test_interview_prep_and_outreach()
    test_laya_screening_and_choices()
    test_laya_job_triage()
    print("\n========================================================================")
    print("🎉 ALL TESTS PASSED SUCCESSFULLY!")
    print("========================================================================")
